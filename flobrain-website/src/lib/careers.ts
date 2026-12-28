/**
 * Careers data for the FloBrain /careers page.
 *
 * Roles come from the shared FloLabs internships CMS (Strapi). The CMS sends no
 * CORS headers, so it is only fetched on the server and filtered to the roles
 * relevant to FloBrain. If the fetch fails, the bundled snapshot below is used
 * so the page never renders empty.
 */

const INTERNSHIPS_API_URL =
  "https://strapi-production-7ecb.up.railway.app/api/internships?pagination[pageSize]=100";

export const INTERNSHIPS_HUB_URL = "https://www.flolabs.international/internships";

export const CAREERS_REVALIDATE_SECONDS = 3600;

export type CareerRole = {
  slug: string;
  title: string;
  summary: string;
  location: string;
  duration: string | null;
};

/**
 * The internships FloBrain shows (its slug allowlist), in display order.
 * Also the fallback used when the CMS cannot be reached.
 */
export const CAREER_ROLES_SNAPSHOT: CareerRole[] = [
  {
    slug: "ai-agi-intern",
    title: "AI/AGI Developer",
    summary:
      "Develop and optimize AI algorithms, analyze data, and train machine learning models for real-world intelligent systems.",
    location: "Remote",
    duration: "3-6 months",
  },
  {
    slug: "prompt-engineer-intern",
    title: "Prompt Engineer Intern",
    summary:
      "Work with large language models to design prompts that optimize coding workflows and documentation generation.",
    location: "Remote",
    duration: "3-6 months",
  },
  {
    slug: "machine-learning-engineering-intern",
    title: "Machine Learning Engineering Intern",
    summary:
      "Build AI-driven capabilities with advanced pattern recognition, deep learning, and model training.",
    location: "Remote",
    duration: "3-6 months",
  },
  {
    slug: "software-development-intern",
    title: "Software Development Intern",
    summary:
      "Develop and integrate the software systems that control and manage advanced AI-enabled devices.",
    location: "Remote",
    duration: "3-6 months",
  },
  {
    slug: "embedded-systems-intern",
    title: "Embedded Systems Intern",
    summary:
      "Write firmware and microcontroller code, working on real-time embedded systems and hardware-software integration.",
    location: "Remote",
    duration: "3-6 months",
  },
  {
    slug: "computer-vision-engineering-intern",
    title: "Computer Vision Engineering Intern",
    summary:
      "Develop the visual processing capabilities of AI-enabled devices with advanced computer vision algorithms.",
    location: "Remote",
    duration: "3-6 months",
  },
];

type StrapiInternship = {
  slug?: unknown;
  title?: unknown;
  description?: unknown;
  location?: unknown;
  duration?: unknown;
  internship_status?: unknown;
};

type StrapiEntry = StrapiInternship & { attributes?: StrapiInternship };

function asText(value: unknown): string | null {
  if (typeof value !== "string") return null;
  const trimmed = value.trim();
  return trimmed.length > 0 ? trimmed : null;
}

const SUMMARY_MAX_LENGTH = 220;

/** First sentence of the CMS description, without its "Overview" heading. */
function summarize(description: unknown): string | null {
  const text = asText(description);
  if (!text) return null;

  const cleaned = text
    .replace(/^overview\s*/i, "")
    .replace(/\s+([,.;:])/g, "$1")
    .replace(/\s+/g, " ")
    .trim();
  if (!cleaned) return null;

  const firstSentence = cleaned.match(/^.+?[.!?](?=\s|$)/)?.[0] ?? cleaned;
  if (firstSentence.length <= SUMMARY_MAX_LENGTH) return firstSentence;

  const cut = firstSentence.slice(0, SUMMARY_MAX_LENGTH);
  return `${cut.slice(0, cut.lastIndexOf(" "))}…`;
}

function toCareerRole(entry: StrapiEntry, fallback: CareerRole): CareerRole {
  const data = entry.attributes ?? entry;
  return {
    slug: fallback.slug,
    title: asText(data.title) ?? fallback.title,
    summary: summarize(data.description) ?? fallback.summary,
    location: asText(data.location) ?? fallback.location,
    duration: asText(data.duration) ?? fallback.duration,
  };
}

/** Roles for FloBrain, live from the CMS with the snapshot as fallback. */
export async function getCareerRoles(): Promise<CareerRole[]> {
  try {
    const response = await fetch(INTERNSHIPS_API_URL, {
      next: { revalidate: CAREERS_REVALIDATE_SECONDS },
    });
    if (!response.ok) return CAREER_ROLES_SNAPSHOT;

    const payload: unknown = await response.json();
    const entries =
      payload && typeof payload === "object" && Array.isArray((payload as { data?: unknown }).data)
        ? (payload as { data: StrapiEntry[] }).data
        : [];

    const bySlug = new Map<string, StrapiEntry>();
    for (const entry of entries) {
      const slug = asText((entry.attributes ?? entry).slug);
      if (slug) bySlug.set(slug, entry);
    }

    const roles = CAREER_ROLES_SNAPSHOT.flatMap((fallback) => {
      const entry = bySlug.get(fallback.slug);
      if (!entry) return [];
      const status = asText((entry.attributes ?? entry).internship_status);
      if (status && status.toLowerCase() !== "open") return [];
      return [toCareerRole(entry, fallback)];
    });

    return roles.length > 0 ? roles : CAREER_ROLES_SNAPSHOT;
  } catch {
    return CAREER_ROLES_SNAPSHOT;
  }
}

export function internshipUrl(slug: string): string {
  return `${INTERNSHIPS_HUB_URL}/${slug}`;
}
