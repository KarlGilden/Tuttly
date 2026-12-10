import { CorrectedBubble } from "./CorrectedBubble";
import { Fragment, useEffect, useRef, useState } from "react";
import type { FormEvent } from "react";
import { NavLink, useNavigate, useParams } from "react-router";
import { ApiError } from "../../api/ApiError";
import type {
	Component,
	Correction,
	Message,
	SessionDetail,
	Submission,
	Turn,
} from "../../api/types";
import { useSessions } from "../../api/queries/useSessions";
import { useSessionDetail } from "../../api/queries/useSessionDetail";
import { useCreateSession } from "../../api/mutations/useCreateSession";
import { useSendMessage } from "../../api/mutations/useSendMessage";
import { useRetryComponent } from "../../api/mutations/useRetryComponent";
import { paths } from "../../router/paths";
import { DEFAULT_LANGUAGE_ISO } from "../../constants";

const dateFormat = new Intl.DateTimeFormat(undefined, {
	month: "short",
	day: "numeric",
	hour: "numeric",
	minute: "2-digit",
});

export function ChatPage() {
	const { sessionId, iso = DEFAULT_LANGUAGE_ISO } = useParams();
	return (
		<main className="mx-auto grid min-h-0 w-full max-w-6xl flex-1 grid-rows-[auto_minmax(0,1fr)] md:grid-cols-[17rem_minmax(0,1fr)] md:grid-rows-1">
			<SessionList iso={iso} />
			{sessionId ? (
				<Chat key={sessionId} sessionId={sessionId} />
			) : (
				<section className="min-h-0 overflow-y-auto px-5 py-6 sm:px-8">
					<h1 className="font-display text-3xl font-semibold">
						German practice
					</h1>
					<p className="mt-2 text-muted-foreground">
						Start a new session or open a previous conversation.
					</p>
				</section>
			)}
		</main>
	);
}

function SessionList({ iso }: { iso: string }) {
	const navigate = useNavigate();
	const sessions = useSessions();
	const createSession = useCreateSession();

	return (
		<aside className="flex max-h-[30dvh] min-h-0 min-w-0 flex-col overflow-y-auto border-b border-border px-5 py-3 md:max-h-none md:border-r md:border-b-0 md:px-6 md:py-6">
			<div className="mb-2 flex shrink-0 flex-wrap items-center justify-between gap-3 md:block">
				<h2 className="text-lg font-semibold">Sessions</h2>
				<button
					type="button"
					className="action md:mt-3 md:w-full"
					disabled={createSession.isPending}
					onClick={() =>
						createSession.mutate(undefined, {
							onSuccess: (session) =>
								navigate(
									paths.conversation(iso, session.id),
								),
						})
					}
				>
					{createSession.isPending ? "Creating…" : "New session"}
				</button>
			</div>
			{createSession.error && (
				<p className="mb-4 text-sm text-destructive" role="alert">
					{createSession.error.message}
				</p>
			)}
			{sessions.isPending && (
				<p className="text-sm text-muted-foreground" role="status">
					Loading sessions…
				</p>
			)}
			{sessions.error && (
				<p className="text-sm text-destructive" role="alert">
					{sessions.error.message}{" "}
					<button
						type="button"
						className="cursor-pointer underline"
						onClick={() => void sessions.refetch()}
					>
						Retry
					</button>
				</p>
			)}
			{sessions?.data?.length === 0 && (
				<p className="text-sm text-muted-foreground">No sessions yet.</p>
			)}
			<nav
				aria-label="Sessions"
				className="min-h-0 overflow-y-auto overscroll-contain md:flex-1"
			>
				<ul className="space-y-1">
					{sessions?.data?.map((session) => (
						<li key={session.id}>
							<NavLink
								to={paths.conversation(iso, session.id)}
								className="block rounded-md px-3 py-2 text-sm hover:bg-card aria-[current=page]:bg-secondary aria-[current=page]:font-semibold"
							>
								{dateFormat.format(new Date(session.created_at))}
							</NavLink>
						</li>
					))}
				</ul>
			</nav>
		</aside>
	);
}

type SaveNotice = Submission & {
	savedMessage?: Message;
	status: "checking" | "refreshed" | "unavailable";
};

function Chat({ sessionId }: { sessionId: string }) {
	const [draft, setDraft] = useState("");
	const [sendError, setSendError] = useState("");
	const [notices, setNotices] = useState<SaveNotice[]>([]);
	const transcript = useRef<HTMLOListElement>(null);
	const session = useSessionDetail(sessionId);
	async function reloadHistory() {
		return (await session.refetch({ throwOnError: true })).data;
	}

	async function reconcileSubmission(notice: SaveNotice) {
		setNotices((current) =>
			current.map((item) =>
				item.id === notice.id ? { ...item, status: "checking" } : item,
			),
		);
		try {
			const history = await reloadHistory();
			const saved = notice.savedMessage;
			const turn =
				saved &&
				history?.turns.find((item) => item.user_message.id === saved.id);
			if (turn && turn.reply && turn.review) {
				setNotices((current) =>
					current.filter((item) => item.id !== notice.id),
				);
				return;
			}
			setNotices((current) =>
				current.map((item) =>
					item.id === notice.id ? { ...item, status: "refreshed" } : item,
				),
			);
		} catch {
			setNotices((current) =>
				current.map((item) =>
					item.id === notice.id ? { ...item, status: "unavailable" } : item,
				),
			);
		}
	}

	const send = useSendMessage(sessionId);

	function handleSendError(error: Error, submission: Submission) {
		if (error instanceof ApiError && error.submissionRejected) {
			setDraft(submission.text);
			setSendError(error.message);
			return;
		}
		const notice: SaveNotice = {
			...submission,
			savedMessage: error instanceof ApiError ? error.savedMessage : undefined,
			status: "checking",
		};
		setNotices((current) => [...current, notice]);
		void reconcileSubmission(notice);
	}
	const turns = session.data?.turns ?? [];
	const pending = send.isPending ? send.variables : undefined;
	const messageCount = turns.reduce(
		(count, turn) => count + (turn.reply?.status === "succeeded" ? 2 : 1),
		0,
	);

	useEffect(() => {
		if (transcript.current)
			transcript.current.scrollTop = transcript.current.scrollHeight;
	}, [messageCount, pending]);

	function submit(event: FormEvent<HTMLFormElement>) {
		event.preventDefault();
		if (!draft.trim() || send.isPending) return;
		setSendError("");
		setDraft("");
		send.mutate(
			{ id: crypto.randomUUID(), text: draft },
			{ onError: handleSendError },
		);
	}

	return (
		<section className="flex min-h-0 min-w-0 flex-col overflow-y-auto px-5 py-4 sm:px-8 md:py-6">
			<h1 className="text-3xl font-semibold tracking-tight">German practice</h1>
			{session.isPending && (
				<p className="mt-4 text-muted-foreground" role="status">
					Loading conversation…
				</p>
			)}
			{session.error && (
				<p className="mt-4 text-sm text-destructive" role="alert">
					{session.error.message}{" "}
					<button
						type="button"
						className="cursor-pointer underline"
						onClick={() => void session.refetch()}
					>
						Retry
					</button>
				</p>
			)}
			{session.data && (
				<div className="mt-3 flex min-h-0 flex-1 flex-col">
					<ol
						ref={transcript}
						aria-label="Conversation"
						className="flex min-h-0 flex-1 flex-col gap-5 overflow-y-auto overscroll-contain py-3"
					>
						{turns.length === 0 && !pending && (
							<li className="text-muted-foreground">
								Say hello in German to begin.
							</li>
						)}
						{turns.map((turn) => (
							<Fragment key={turn.user_message.id}>
								<ChatMessage
									key={`${turn.user_message.id}:user`}
									message={turn.user_message}
									corrections={turn.corrections}
								/>
								{turn.reply?.status === "succeeded" && (
									<ChatMessage
										key={`${turn.reply.message.id}:assistant`}
										message={turn.reply.message}
									/>
								)}
							</Fragment>
						))}
						{pending && (
							<>
								<ChatMessage message={{ role: "user", text: pending.text }} />
								<li className="self-start rounded-3xl rounded-bl-md bg-muted px-5 py-3">
									<div role="status">
										<span className="sr-only">
											Waiting for the reply and review…
										</span>
										<span
											aria-hidden="true"
											className="flex h-4 items-center gap-1"
										>
											<span className="size-1.5 rounded-full bg-muted-foreground motion-safe:animate-bounce" />
											<span className="size-1.5 rounded-full bg-muted-foreground motion-safe:animate-bounce [animation-delay:120ms]" />
											<span className="size-1.5 rounded-full bg-muted-foreground motion-safe:animate-bounce [animation-delay:240ms]" />
										</span>
									</div>
								</li>
							</>
						)}
					</ol>
					<div className="max-h-[20%] shrink-0 space-y-3 overflow-y-auto py-2 empty:hidden">
						{turns.map((turn) => (
							<Fragment key={turn.user_message.id}>
								<RetryControl
									sessionId={sessionId}
									turn={turn}
									component="reply"
									reloadHistory={reloadHistory}
								/>
								<RetryControl
									sessionId={sessionId}
									turn={turn}
									component="review"
									reloadHistory={reloadHistory}
								/>
							</Fragment>
						))}
					</div>
					<form onSubmit={submit} className="max-h-[50%] shrink-0 overflow-y-auto border-t border-border pt-3">
						{sendError && (
							<p className="mb-3 text-sm text-destructive" role="alert">
								{sendError}
							</p>
						)}
						{notices.map((notice) => (
							<div
								key={notice.id}
								className="mb-3 rounded-md bg-muted px-3 py-2 text-sm"
							>
								<p role="status">
									{notice.savedMessage
										? "Message saved. The reply or review could not be confirmed."
										: "Message save is unconfirmed."}
									{notice.status === "refreshed" &&
										!notice.savedMessage &&
										" Check the refreshed conversation before sending again."}
									{notice.status === "unavailable" &&
										" History could not be reloaded."}
									{notice.status === "checking" && " Checking saved history."}
								</p>
								{!turns.some(
									(turn) => turn.user_message.id === notice.savedMessage?.id,
								) && (
									<p
										lang="de"
										className="mt-1 whitespace-pre-wrap wrap-anywhere"
									>
										{notice.text}
									</p>
								)}
								<div className="mt-2 flex gap-3">
									<button
										type="button"
										className="underline"
										disabled={notice.status === "checking"}
										onClick={() => void reconcileSubmission(notice)}
									>
										Check history
									</button>
									<button
										type="button"
										className="underline"
										onClick={() =>
											setNotices((current) =>
												current.filter((item) => item.id !== notice.id),
											)
										}
									>
										Dismiss
									</button>
								</div>
							</div>
						))}
						<div className="flex items-end gap-2 rounded-3xl border border-input bg-card p-1 focus-within:border-ring">
							<textarea
								aria-label="Message"
								aria-describedby="composer-shortcuts"
								enterKeyHint="send"
								rows={1}
								value={draft}
								onChange={(event) => setDraft(event.target.value)}
								onKeyDown={(event) => {
									if (event.key !== "Enter" || event.shiftKey || event.nativeEvent.isComposing || event.nativeEvent.keyCode === 229) return;
									event.preventDefault();
									if (!event.repeat) event.currentTarget.form?.requestSubmit();
								}}
								readOnly={send.isPending}
								className="field-sizing-content max-h-32 min-h-11 min-w-0 flex-1 resize-none bg-transparent py-2.5 pl-4 pr-1 leading-6 focus:outline-none"
							/>
							<span id="composer-shortcuts" className="sr-only">Enter to send. Shift and Enter for a new line.</span>
							<button
								type="submit"
								aria-label="Send message"
								title="Send message"
								className="grid size-11 shrink-0 cursor-pointer place-items-center rounded-full bg-primary text-primary-foreground hover:bg-primary/90 focus-visible:outline-offset-0 disabled:cursor-default disabled:bg-muted disabled:text-muted-foreground"
								disabled={send.isPending || !draft.trim()}
							>
								<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className="size-5">
									<path d="M12 19V5m-7 7 7-7 7 7" />
								</svg>
							</button>
						</div>
					</form>
				</div>
			)}
		</section>
	);
}

function RetryControl({
	sessionId,
	turn,
	component,
	reloadHistory,
}: {
	sessionId: string;
	turn: Turn;
	component: Component;
	reloadHistory: () => Promise<SessionDetail | undefined>;
}) {
	const [check, setCheck] = useState<"checking" | "unconfirmed" | null>(null);
	const turnId = turn.user_message.id;
	const failed = turn[component]?.status === "failed";

	async function checkOutcome() {
		setCheck("checking");
		try {
			const history = await reloadHistory();
			const saved = history?.turns.find(
				(item) => item.user_message.id === turnId,
			);
			setCheck(saved?.[component] ? null : "unconfirmed");
		} catch {
			setCheck("unconfirmed");
		}
	}

	const retry = useRetryComponent(sessionId, turnId, component);

	if (!failed && !retry.isPending && !check) return null;

	const label = component === "reply" ? "Reply" : "Review";
	return (
		<div className="text-sm">
			<p className="text-muted-foreground" role="status">
				{retry.isPending
					? `Retrying ${component}…`
					: check === "checking"
						? `Checking saved ${component}…`
						: check === "unconfirmed"
							? `${label} save is unconfirmed.`
							: `${label} unavailable.`}{" "}
				<span lang="de">“{turn.user_message.text}”</span>
			</p>
			{check === "unconfirmed" ? (
				<button
					type="button"
					className="cursor-pointer underline"
					onClick={() => void checkOutcome()}
				>
					Check history
				</button>
			) : (
				<button
					type="button"
					className="cursor-pointer underline disabled:cursor-default"
					disabled={retry.isPending || !!check}
					onClick={() =>
						retry.mutate(undefined, { onError: () => void checkOutcome() })
					}
				>
					Retry {component}
				</button>
			)}
		</div>
	);
}

function ChatMessage({
	message,
	corrections,
}: {
	message: Pick<Message, "role" | "text">;
	corrections?: Correction[];
}) {
	const isUser = message.role === "user";
	const marked = isUser && !!corrections?.length;
	const content = (
		<>
			<span className="mb-1 flex items-center justify-between gap-3 text-xs font-semibold text-muted-foreground">
				{isUser ? "You" : "Tuttly"}
				{marked && <span aria-hidden="true" className="grid size-4 place-items-center rounded-full border border-destructive font-bold text-destructive">!</span>}
			</span>
			<span lang="de" className="block whitespace-pre-wrap wrap-anywhere">{message.text}</span>
		</>
	);

	return (
		<li className={`max-w-[92%] sm:max-w-[80%] ${isUser ? "self-end" : "self-start"}`}>
			{marked ? (
				<CorrectedBubble corrections={corrections}>
					{content}
					<span className="sr-only">View corrections ({corrections.length})</span>
				</CorrectedBubble>
			) : (
				<div className={`rounded-3xl px-5 py-3 ${isUser ? "rounded-br-md bg-secondary" : "rounded-bl-md bg-muted"}`}>{content}</div>
			)}
		</li>
	);
}
