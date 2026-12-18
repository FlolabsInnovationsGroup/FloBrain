// Wording of the scorecard rating blocks (same copy as scorecards/pdf.py on the backend).
import type { RatingValue, ScorecardBlock, ScorecardSection } from "@/lib/api/scorecards";

export type RatingOption = {
  value: RatingValue;
  label?: string;
  description?: string;
};

export type RatingBlock = {
  id: ScorecardBlock;
  title: string;
  question: string;
  options: RatingOption[];
};

export type RatingSection = {
  id: ScorecardSection;
  title: string;
  blocks: RatingBlock[];
};

export const RATING_SECTIONS: RatingSection[] = [
  {
    id: "work",
    title: "Work",
    blocks: [
      {
        id: "quality",
        title: "Quality of Work & deliverable Readiness",
        question: "Is the work accurate, complete and ready to use?",
        options: [
          {
            value: "1",
            label: "Developing Quality",
            description: "Work is progressing and benefits from additional guidance.",
          },
          {
            value: "2",
            label: "Functional Deliverable",
            description: "Work is usable after revisions or corrections.",
          },
          {
            value: "3",
            label: "Ready for Review",
            description: "Work is complete and requires only minor tweaks.",
          },
          {
            value: "4",
            label: "Ready to Deliver",
            description: "Work is polished, ready for use, and suitable as reference or re-use.",
          },
          {
            value: "no",
            description: "Not observed",
          },
        ],
      },
      {
        id: "team-goals",
        title: "Contribution to Team Goals",
        question: "Did their work move the team's project forward?",
        options: [
          {
            value: "1",
            label: "Emerging Contribution",
            description: "Supports team through assigned tasks.",
          },
          {
            value: "2",
            label: "Supporting Progress",
            description: "Contributed to specific tasks and smaller deliverables.",
          },
          {
            value: "3",
            label: "Driving Progress",
            description: "Helped move key deliverables and team objective forward.",
          },
          {
            value: "4",
            label: "Significant Impact",
            description: "Made a meaningful difference in project outcomes.",
          },
          {
            value: "no",
            description: "Not observed",
          },
        ],
      },
    ],
  },
  {
    id: "growth",
    title: "Growth",
    blocks: [
      {
        id: "initiative",
        title: "Initiative",
        question: "Do they find the next thing to do?",
        options: [
          {
            value: "1",
            label: "Responds to Direction",
            description: "Completes assigned work and follows established priorities.",
          },
          {
            value: "2",
            label: "Takes on Opportunities",
            description: "Takes on additional work when prompted or requested.",
          },
          {
            value: "3",
            label: "Self-Directed",
            description:
              "Identifies next steps within assigned responsibilities to move work forward.",
          },
          {
            value: "4",
            label: "Proactive Contributor",
            description: "Recognizes gaps, brings them forward and offers to take the work.",
          },
          {
            value: "no",
            description: "Not observed",
          },
        ],
      },
      {
        id: "learning",
        title: "Learning and Growth",
        question: "Compared with their last scorecard",
        options: [
          {
            value: "1",
            label: "Needs Improvement",
            description: "Same gaps keep coming back despite previous feedback.",
          },
          {
            value: "2",
            label: "Developing",
            description: "Acknowledges feedback and applies some suggested improvements.",
          },
          {
            value: "3",
            label: "Proficient",
            description: "Consistently applies feedback and demonstrates improvement.",
          },
          {
            value: "4",
            label: "Advanced",
            description: "Learns new skills independently and applies them to new challenges.",
          },
          {
            value: "no",
            description: "Not observed",
          },
        ],
      },
    ],
  },
  {
    id: "people",
    title: "People",
    blocks: [
      {
        id: "collaboration",
        title: "Collaboration",
        question: "How do they work with the team?",
        options: [
          {
            value: "1",
            label: "Disconnected from the team",
            description: "Works in isolation and frequently misses communication.",
          },
          {
            value: "2",
            label: "Participates when Prompted",
            description: "Cooperates when asked; needs prompting to coordinate.",
          },
          {
            value: "3",
            label: "Dependable Team Contributor",
            description: "Communicates effectively and provides clear, timely hand-offs.",
          },
          {
            value: "4",
            label: "Improves how the team works",
            description: "Actively strengthens team collaboration and helps others.",
          },
          {
            value: "no",
            description: "Not observed",
          },
        ],
      },
      {
        id: "communication",
        title: "Communication",
        question: "Are their updates clear and on time?",
        options: [
          {
            value: "1",
            label: "Updates missing or late",
          },
          {
            value: "2",
            label: "Updates when asked",
          },
          {
            value: "3",
            label: "Clear, on-time updates",
          },
          {
            value: "4",
            label: "Updates others act on without follow-up",
          },
          {
            value: "no",
            description: "Not observed",
          },
        ],
      },
      {
        id: "mentorship",
        title: "Mentorship",
        question: "Do they help other interns learn?",
        options: [
          {
            value: "1",
            label: "Dismissive when asked for help",
          },
          {
            value: "2",
            label: "Helps when asked",
          },
          {
            value: "3",
            label: "Offers help without being asked",
          },
          {
            value: "4",
            label: "Teaches others; lifts the team's skills",
          },
          {
            value: "no",
            description: "Not observed",
          },
        ],
      },
    ],
  },
];
