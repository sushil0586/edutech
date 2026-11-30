import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import {
  documentationArticles,
  getDocumentationArticle,
  roleLabel,
} from "@/lib/docs/catalog";

type Props = { params: Promise<{ slug: string }> };

export function generateStaticParams() {
  return documentationArticles.map((article) => ({ slug: article.slug }));
}

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const article = getDocumentationArticle((await params).slug);
  return article
    ? { title: `${article.title} | Nexora Help`, description: article.summary }
    : { title: "Guide not found | Nexora Help" };
}

export default async function DocumentationArticlePage({ params }: Props) {
  const article = getDocumentationArticle((await params).slug);
  if (!article) notFound();
  const related = article.related.map(getDocumentationArticle).filter(Boolean);

  return (
    <main className="docsPage docsArticlePage">
      <header className="docsArticleTopbar">
        <div className="container">
          <Link className="brand" href="/doc">
            <span className="brandMark">N</span>
            <span className="brandText"><strong>Nexora</strong><small>Help center</small></span>
          </Link>
          <nav aria-label="Documentation"><Link href="/doc">All guides</Link><Link href="/support">Support</Link><Link href="/login">Sign in</Link></nav>
        </div>
      </header>

      <div className="container docsArticleLayout">
        <aside className="docsArticleRail" aria-label="Guide summary">
          <Link className="docsBackLink" href="/doc">← All documentation</Link>
          <dl>
            <div><dt>Category</dt><dd>{article.category}</dd></div>
            <div><dt>For</dt><dd>{article.roles.map(roleLabel).join(", ")}</dd></div>
            <div><dt>Time</dt><dd>{article.minutes} minutes</dd></div>
            <div><dt>Updated</dt><dd>{article.updated}</dd></div>
          </dl>
          <nav className="docsOnThisPage" aria-label="On this page">
            <strong>On this page</strong>
            <a href="#before-you-start">Before you start</a>
            <a href="#steps">Steps</a>
            <a href="#expected-result">Expected result</a>
            <a href="#troubleshooting">Troubleshooting</a>
          </nav>
        </aside>

        <article className="docsArticle">
          <header>
            <span className="eyebrow">{article.category}</span>
            <h1>{article.title}</h1>
            <p>{article.summary}</p>
            {article.route && <Link className="button buttonPrimary docsRouteLink" href={article.route}>Open this workspace <span aria-hidden="true">→</span></Link>}
          </header>

          <section id="before-you-start">
            <h2>Before you start</h2>
            <ul className="docsChecklist">{article.prerequisites.map((item) => <li key={item}>{item}</li>)}</ul>
          </section>

          <section id="steps">
            <h2>Steps</h2>
            <ol className="docsSteps">
              {article.steps.map((step) => <li key={step.title}><div><strong>{step.title}</strong><p>{step.detail}</p></div></li>)}
            </ol>
          </section>

          <section id="expected-result" className="docsExpected">
            <h2>Expected result</h2><p>{article.expected}</p>
          </section>

          <section id="troubleshooting">
            <h2>Troubleshooting</h2>
            <div className="docsTroubleshooting">
              {article.troubleshooting.map((item) => <details key={item.problem}><summary>{item.problem}</summary><p>{item.resolution}</p></details>)}
            </div>
          </section>

          {related.length > 0 && <section><h2>Related guides</h2><div className="docsRelated">{related.map((item) => item && <Link href={`/doc/${item.slug}`} key={item.slug}><strong>{item.title}</strong><span>{item.summary}</span></Link>)}</div></section>}
        </article>
      </div>
    </main>
  );
}
