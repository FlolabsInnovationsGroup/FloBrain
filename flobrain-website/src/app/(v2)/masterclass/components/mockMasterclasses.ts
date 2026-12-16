export type Masterclass = {
  id: string;
  title: string;
  notionUrl: string;
};

export const masterclasses: readonly Masterclass[] = [
  {
    id: "ai-product-foundations",
    title: "AI Product Foundations",
    notionUrl: "https://www.notion.so/AI-Product-Foundations",
  },
  {
    id: "workflow-orchestration",
    title: "Workflow Orchestration Deep Dive",
    notionUrl: "https://www.notion.so/Workflow-Orchestration-Deep-Dive",
  },
  {
    id: "leading-high-performing-teams",
    title: "Leading High-Performing Teams",
    notionUrl: "https://www.notion.so/Leading-High-Performing-Teams",
  },
  {
    id: "prompt-engineering-practice",
    title: "Prompt Engineering in Practice",
    notionUrl: "https://www.notion.so/Prompt-Engineering-in-Practice",
  },
  {
    id: "data-privacy-by-design",
    title: "Data Privacy by Design",
    notionUrl: "https://www.notion.so/Data-Privacy-by-Design",
  },
  {
    id: "designing-intern-onboarding",
    title: "Designing Intern Onboarding",
    notionUrl: "https://www.notion.so/Designing-Intern-Onboarding",
  },
];
