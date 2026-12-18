import type { Metadata } from "next";
import { ArrowRight, Clock, MapPin } from "lucide-react";
import { getCareerRoles, INTERNSHIPS_HUB_URL, internshipUrl } from "@/lib/careers";

// Must be a literal; matches CAREERS_REVALIDATE_SECONDS in @/lib/careers.
export const revalidate = 3600;

const DESCRIPTION =
  "Remote internships at FloBrain: work on AI/AGI, prompt engineering, machine learning, software, embedded systems, and computer vision for AI-enabled devices.";

export const metadata: Metadata = {
  title: "Careers",
  description: DESCRIPTION,
  alternates: { canonical: "/careers" },
  openGraph: {
    title: "Careers | FloBrain",
    description: DESCRIPTION,
    url: "/careers",
  },
};

export default async function CareersPage() {
  const roles = await getCareerRoles();

  return (
    <div className="fb-contact-page relative min-h-screen">
      <section className="relative z-10 pt-12 pb-10 sm:pt-16 sm:pb-12 md:pt-20 md:pb-16">
        <div className="mx-auto w-full max-w-7xl px-4 sm:px-6 md:px-8">
          <h1 className="fb-contact-hero-title mb-4 text-[22px] font-bold leading-tight sm:text-[28px] md:text-[32px] lg:text-[36px]">
            Build the intelligence layer with us
          </h1>
          <p className="fb-contact-hero-body max-w-[90%] text-sm leading-relaxed sm:max-w-[80%] sm:text-base md:max-w-[70%] md:text-lg lg:max-w-[60%] lg:text-xl">
            FloBrain gives AI-enabled devices and apps workflow orchestration, persistent memory,
            and privacy-first AI. These remote internships put you on the models, prompts, software,
            and hardware behind it.
          </p>
        </div>
      </section>

      <main className="relative z-10 pb-16 sm:pb-20 md:pb-24">
        <div className="mx-auto w-full max-w-7xl px-4 sm:px-6 md:px-8">
          <h2 className="fb-contact-section-label mb-5 text-lg font-bold uppercase tracking-wider sm:mb-6 sm:text-xl">
            Open roles
          </h2>

          <ul className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
            {roles.map((role) => (
              <li key={role.slug}>
                <article className="fb-contact-side-card flex h-full flex-col rounded-xl border p-5 transition-colors duration-200 sm:p-6">
                  <h3 className="fb-contact-heading mb-2 text-lg font-semibold">{role.title}</h3>
                  <p className="fb-contact-text-muted mb-4 line-clamp-3 text-sm leading-relaxed">
                    {role.summary}
                  </p>
                  <p className="fb-contact-text-subtle mb-5 flex flex-wrap gap-x-4 gap-y-1 text-sm">
                    <span className="inline-flex items-center gap-1.5">
                      <MapPin size={14} aria-hidden="true" />
                      {role.location}
                    </span>
                    {role.duration ? (
                      <span className="inline-flex items-center gap-1.5">
                        <Clock size={14} aria-hidden="true" />
                        {role.duration}
                      </span>
                    ) : null}
                  </p>
                  <a
                    href={internshipUrl(role.slug)}
                    className="fb-contact-btn mt-auto inline-flex items-center justify-center gap-2 self-start rounded-xl px-5 py-2.5 text-sm font-semibold transition-opacity duration-200"
                    aria-label={`Apply for ${role.title}`}
                  >
                    Apply
                    <ArrowRight size={16} aria-hidden="true" />
                  </a>
                </article>
              </li>
            ))}
          </ul>

          <p className="mt-10 text-sm sm:text-base">
            <a
              href={INTERNSHIPS_HUB_URL}
              className="fb-contact-link inline-flex items-center gap-1.5 font-medium transition-colors"
            >
              See all FloLabs internships
              <ArrowRight size={16} aria-hidden="true" />
            </a>
          </p>
        </div>
      </main>
    </div>
  );
}
