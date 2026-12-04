import { Link } from "react-router";
import { createSignInDestination } from "../../auth/return-destination";
import { defaultAppPath } from "../../router/paths";

export function HomePage() {
  return (
    <main className="mx-auto flex min-h-dvh max-w-5xl flex-col px-6 py-7 sm:px-12">
      <span className="font-display text-2xl font-bold tracking-tight text-primary">Tuttly</span>
      <div className="my-auto grid items-center gap-12 py-16 md:grid-cols-2 md:gap-16">
        <section>
          <h1 className="max-w-sm font-display text-5xl leading-tight font-bold tracking-tight">
            Practise German in conversation.
          </h1>
          <p className="mt-4 max-w-sm text-lg leading-relaxed text-muted-foreground">
            Chat in German and see corrections alongside your messages.
          </p>
          <Link className="action mt-7" to={createSignInDestination(defaultAppPath)}>Sign in to practise</Link>
        </section>
        <figure className="space-y-4 rounded-lg bg-card p-6 sm:p-8">
          <figcaption className="text-sm font-semibold text-muted-foreground">Example conversation</figcaption>
          <p lang="de" className="ms-auto w-fit rounded-lg bg-secondary px-4 py-3 text-secondary-foreground">Ich lerne Deutsch seit ein Jahr.</p>
          <p lang="de" className="ms-auto w-fit border-l-2 border-primary ps-3 text-sm"><del>seit ein Jahr</del> &rarr; <strong>seit einem Jahr</strong></p>
          <p lang="de" className="w-fit rounded-lg bg-muted px-4 py-3">Was macht dir beim Lernen Spa&szlig;?</p>
        </figure>
      </div>
    </main>
  );
}
