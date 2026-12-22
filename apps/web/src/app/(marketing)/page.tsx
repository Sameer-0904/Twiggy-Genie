export default function HomePage() {
  return (
    <main className="mx-auto flex min-h-screen max-w-4xl flex-col items-center justify-center px-6 text-center">
      <span className="rounded-full border border-neutral-800 px-3 py-1 text-xs uppercase tracking-widest text-neutral-400">
        Phase 0 Foundation
      </span>
      <h1 className="mt-4 text-4xl font-semibold tracking-tight sm:text-5xl">
        Twiggy Genie
      </h1>
      <p className="mt-3 max-w-xl text-sm text-neutral-400 sm:text-base">
        Repository foundation configured with Next.js, TypeScript, and Tailwind CSS.
      </p>
    </main>
  );
}
