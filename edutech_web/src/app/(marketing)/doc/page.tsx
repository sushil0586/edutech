import type { Metadata } from "next";
import Link from "next/link";
import { Suspense } from "react";
import { DocsExplorer } from "@/components/docs/docs-explorer";
import { primaryNavigation } from "@/lib/site-content";

export const metadata: Metadata = {
  title: "Help and documentation | Nexora",
  description: "Step-by-step Nexora guidance for students, teachers, parents, institute teams, and platform administrators.",
};

export default function DocumentationPage() {
  return (
    <main className="docsPage">
      <header className="container marketingTopbar docsTopbar">
        <Link className="brand" href="/">
          <span className="brandMark">N</span>
          <span className="brandText"><strong>Nexora</strong><small>Help center</small></span>
        </Link>
        <nav className="marketingNavLinks" aria-label="Primary">
          {primaryNavigation.map((item) => <Link href={item.href} key={item.href}>{item.label}</Link>)}
        </nav>
        <div className="navActions">
          <Link className="button buttonGhost" href="/support">Support</Link>
          <Link className="button buttonPrimary" href="/login">Sign in</Link>
        </div>
      </header>

      <section className="docsIntro">
        <div className="container docsIntroInner">
          <span className="eyebrow">Nexora documentation</span>
          <h1>Find the answer. Complete the task.</h1>
          <p>Practical, role-specific guidance for every Nexora workspace, from first sign-in to exam operations and reporting.</p>
          <div className="docsQuickLinks" aria-label="Popular guides">
            <Link href="/doc/sign-in-and-account-recovery">Sign in and recovery</Link>
            <Link href="/doc/student-take-a-test">Take a test</Link>
            <Link href="/doc/teacher-create-and-publish-an-exam">Create an exam</Link>
            <Link href="/doc/get-support">Get support</Link>
          </div>
        </div>
      </section>

      <div className="container docsMain">
        <Suspense fallback={<div className="docsEmpty" role="status">Loading documentation…</div>}>
          <DocsExplorer />
        </Suspense>
      </div>
    </main>
  );
}
