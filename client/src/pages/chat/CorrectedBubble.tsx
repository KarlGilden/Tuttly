import { useEffect, useId, useRef, useState } from "react";
import type { ReactNode } from "react";
import type { Correction } from "../../api/types";

export function CorrectedBubble({ corrections, children }: { corrections: Correction[]; children: ReactNode }) {
	const id = useId();
	const trigger = useRef<HTMLButtonElement>(null);
	const popup = useRef<HTMLDivElement>(null);
	const [open, setOpen] = useState(false);
	useEffect(() => {
		if (open && popup.current && trigger.current) return trackPopup(popup.current, trigger.current);
	}, [open]);
	return (
		<>
			<button ref={trigger} type="button" className="cursor-pointer rounded-3xl rounded-br-md bg-secondary px-5 py-3 text-start hover:bg-secondary/75" popoverTarget={id} aria-haspopup="dialog">{children}</button>
			<div ref={popup} id={id} popover="auto" role="dialog" aria-label="Message corrections"
				onBeforeToggle={(event) => {
					if (event.newState !== "open" || !trigger.current) return;
					positionPopup(event.currentTarget, trigger.current);
				}}
				onToggle={(event) => setOpen(event.newState === "open")}
				className="fixed inset-auto m-0 w-80 max-w-[calc(100vw-1rem)] overflow-y-auto overscroll-contain rounded-lg border border-border bg-card px-4 pb-3 text-card-foreground shadow-lg">
				<header className="sticky top-0 flex items-center justify-between bg-card">
					<h2 className="text-sm font-semibold">Corrections</h2>
					<button type="button" popoverTarget={id} popoverTargetAction="hide" aria-label="Close corrections"
						className="-mr-2 grid size-11 cursor-pointer place-items-center rounded-md text-xl text-muted-foreground">&times;</button>
				</header>
				<ul className="space-y-3">
					{corrections.map((item) => (
						<li key={item.id} className="text-sm">
							<p lang="de" className="wrap-anywhere"><del className="text-muted-foreground">{item.original}</del>{" → "}<strong>{item.corrected}</strong></p>
							<p className="mt-1 text-muted-foreground">{item.explanation}</p>
						</li>
					))}
				</ul>
			</div>
		</>
	);
}

function positionPopup(popup: HTMLElement, trigger: HTMLElement) {
	const anchor = trigger.getBoundingClientRect();
	const viewport = window.visualViewport;
	const top = viewport?.offsetTop ?? 0;
	const left = viewport?.offsetLeft ?? 0;
	const height = viewport?.height ?? document.documentElement.clientHeight;
	const width = viewport?.width ?? document.documentElement.clientWidth;
	const gap = 8;
	const below = top + height - anchor.bottom - 2 * gap;
	const above = anchor.top - top - 2 * gap;
	const placeBelow = below >= above;
	const available = Math.max(above, below);
	const maxHeight = height * 0.45;
	const overlapsMessage = available < Math.min(140, maxHeight);

	const popupWidth = Math.min(parseFloat(getComputedStyle(document.documentElement).fontSize) * 20, width - 2 * gap);
	popup.style.width = `${popupWidth}px`;
	popup.style.left = `${Math.max(left + gap, Math.min(anchor.right - popupWidth, left + width - popupWidth - gap))}px`;
	popup.style.top = overlapsMessage ? `${top + height - maxHeight - gap}px` : placeBelow ? `${anchor.bottom + gap}px` : "auto";
	popup.style.bottom = overlapsMessage || placeBelow ? "auto" : `${document.documentElement.clientHeight - anchor.top + gap}px`;
	popup.style.maxHeight = `${overlapsMessage ? maxHeight : Math.min(maxHeight, available)}px`;
}

function trackPopup(popup: HTMLElement, trigger: HTMLElement) {
	const controller = new AbortController();
	const options = { capture: true, passive: true, signal: controller.signal };
	function reposition() { positionPopup(popup, trigger); }
	window.addEventListener("scroll", reposition, options);
	window.addEventListener("resize", reposition, options);
	window.visualViewport?.addEventListener("resize", reposition, options);
	window.visualViewport?.addEventListener("scroll", reposition, options);
	const observer = new IntersectionObserver(([entry]) => {
		if (!entry.isIntersecting && popup.matches(":popover-open")) popup.hidePopover();
	});
	observer.observe(trigger);
	return () => {
		controller.abort();
		observer.disconnect();
	};
}
