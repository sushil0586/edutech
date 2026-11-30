"use client";

import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useMemo } from "react";
import {
  documentationArticles,
  documentationRoles,
  roleLabel,
  type DocumentationRole,
} from "@/lib/docs/catalog";

export function DocsExplorer() {
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const query = searchParams.get("q") ?? "";
  const role = searchParams.get("role") ?? "all";

  function updateFilters(next: { q?: string; role?: string }) {
    const params = new URLSearchParams(searchParams.toString());
    const nextQuery = next.q ?? query;
    const nextRole = next.role ?? role;
    if (nextQuery) {
      params.set("q", nextQuery);
    } else {
      params.delete("q");
    }
    if (nextRole !== "all") {
      params.set("role", nextRole);
    } else {
      params.delete("role");
    }
    router.replace(`${pathname}${params.size ? `?${params.toString()}` : ""}`, { scroll: false });
  }

  const matches = useMemo(() => {
    const normalized = query.trim().toLowerCase();
    return documentationArticles.filter((article) => {
      const roleMatches = role === "all" || article.roles.includes(role as DocumentationRole);
      const searchable = [
        article.title,
        article.summary,
        article.category,
        ...article.keywords,
        ...article.steps.flatMap((step) => [step.title, step.detail]),
      ].join(" ").toLowerCase();
      return roleMatches && (!normalized || searchable.includes(normalized));
    });
  }, [query, role]);

  const grouped = matches.reduce<Record<string, typeof matches>>((groups, article) => {
    (groups[article.category] ??= []).push(article);
    return groups;
  }, {});

  return (
    <section className="docsExplorer" aria-labelledby="docs-library-title">
      <div className="docsControls" role="search">
        <label className="docsSearchField">
          <span>Search documentation</span>
          <input
            type="search"
            value={query}
            onChange={(event) => updateFilters({ q: event.target.value })}
            placeholder="Search tests, results, people, settings..."
          />
        </label>
        <fieldset className="docsRoleFilter">
          <legend>Show guidance for</legend>
          <div>
            {documentationRoles.map((item) => (
              <button
                aria-pressed={role === item.value}
                className={role === item.value ? "docsRoleButton docsRoleButtonActive" : "docsRoleButton"}
                key={item.value}
                onClick={() => updateFilters({ role: item.value })}
                type="button"
              >
                {item.label}
              </button>
            ))}
          </div>
        </fieldset>
      </div>

      <div className="docsResultsHeader">
        <div>
          <span className="eyebrow">Documentation library</span>
          <h2 id="docs-library-title">{matches.length} {matches.length === 1 ? "guide" : "guides"}</h2>
        </div>
        {(query || role !== "all") && (
          <button className="button buttonGhost" type="button" onClick={() => router.replace(pathname, { scroll: false })}>
            Clear filters
          </button>
        )}
      </div>

      {matches.length ? (
        <div className="docsCategoryList">
          {Object.entries(grouped).map(([category, articles]) => (
            <section className="docsCategory" key={category} aria-labelledby={`category-${category.replaceAll(" ", "-")}`}>
              <h3 id={`category-${category.replaceAll(" ", "-")}`}>{category}</h3>
              <div className="docsGuideList">
                {articles.map((article) => (
                  <Link className="docsGuideRow" href={`/doc/${article.slug}`} key={article.slug}>
                    <div>
                      <strong>{article.title}</strong>
                      <p>{article.summary}</p>
                      <span className="docsGuideRoles">
                        {article.roles.map(roleLabel).join(" · ")}
                      </span>
                    </div>
                    <span className="docsGuideMeta">{article.minutes} min <span aria-hidden="true">→</span></span>
                  </Link>
                ))}
              </div>
            </section>
          ))}
        </div>
      ) : (
        <div className="docsEmpty" role="status">
          <strong>No guide matches those filters.</strong>
          <p>Try a shorter search or view guidance for all roles.</p>
        </div>
      )}
    </section>
  );
}
