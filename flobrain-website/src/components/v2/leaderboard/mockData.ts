/**
 * Typed mock data for the Leaderboard Overview screen (Figma frame 893:3344).
 * Shape mirrors the payload the page will consume once the leaderboard API is wired.
 */

export type AvatarTone =
  | "teal"
  | "pink"
  | "orange"
  | "purple"
  | "lilac"
  | "green"
  | "blue"
  | "yellow";

export type RankTone = "gold" | "silver" | "bronze";
export type BadgeRingTone = "bronze" | "silver" | "muted";
export type TextTone = "success" | "neutral" | "muted";
export type TrackedStatus = "confirmed" | "open" | "flagged";
export type MilestoneState = "complete" | "current" | "upcoming";
export type ModuleState = "complete" | "active" | "open";

export interface LeaderboardTab {
  id: string;
  label: string;
}

export interface LeaderboardStatCard {
  id: string;
  label: string;
  value: string;
  note: string;
  noteTone?: TextTone;
  ringPercent?: number;
}

export interface TrackedRow {
  id: string;
  label: string;
  source: string;
  percent: number;
  value: string;
  status: TrackedStatus;
}

export interface InternshipMilestone {
  id: string;
  hours: string;
  date: string;
  state: MilestoneState;
}

export interface PodiumEntry {
  rank: 1 | 2 | 3;
  name: string;
  initials: string;
  points: number;
  tone: AvatarTone;
}

export interface EngagementRow {
  rank: number;
  id: string;
  name: string;
  initials: string;
  tone: AvatarTone;
  team: string;
  weekPoints: number;
  points: number;
  isCurrentUser?: boolean;
}

export interface LeadReviewItem {
  id: string;
  label: string;
  score: number;
  status: string;
  statusTone: TextTone;
}

export interface LeadReviewSection {
  id: string;
  label: string;
  items: readonly LeadReviewItem[];
}

export interface TeamRankingRow {
  rank: number;
  id: string;
  name: string;
  tone: AvatarTone;
  internCount: number;
  milestoneCurrent: number;
  milestoneTotal: number;
  averagePoints: number;
  teamPoints: number;
  isCurrentTeam?: boolean;
}

export interface ChallengeItem {
  id: string;
  title: string;
  description: string;
  current: number;
  total: number;
  percent: number;
  bonus: number;
  ends: string;
}

export interface LearningModule {
  id: string;
  title: string;
  hours?: string;
  points?: number;
  state: ModuleState;
}

export interface BadgeItem {
  id: string;
  name: string;
  bonus: number;
  earned: boolean;
  ringTone: BadgeRingTone;
  progress?: {
    current: number;
    total: number;
  };
}

export interface FloCashEarning {
  id: string;
  label: string;
  amount: number;
}

export interface FloCashReward {
  id: string;
  name: string;
  cost: number;
}

export interface ScoreRule {
  id: string;
  label: string;
  points: number;
}

export interface RecognitionCard {
  id: string;
  name: string;
  initials: string;
  tone: AvatarTone;
  headline: string;
  quote: string;
  nominatedBy: string;
}

export interface FloLabsRow {
  rank: number;
  id: string;
  name: string;
  initials: string;
  tone: AvatarTone;
}

export interface LeaderboardOverviewData {
  tabs: readonly LeaderboardTab[];
  activeTabId: string;
  intern: {
    name: string;
    statusLabel: string;
    team: string;
    lead: string;
    asOfDate: string;
  };
  statCards: readonly LeaderboardStatCard[];
  tracked: {
    meta: string;
    rows: readonly TrackedRow[];
    legend: string;
  };
  internshipProgress: {
    meta: string;
    hoursLogged: number;
    hoursTotal: number;
    milestonesSummary: string;
    milestones: readonly InternshipMilestone[];
    note: string;
  };
  engagement: {
    meta: string;
    podium: readonly PodiumEntry[];
    rankings: readonly EngagementRow[];
    showAllLabel: string;
  };
  leadReview: {
    meta: string;
    overallScore: number;
    overallScale: number;
    summaryNote: string;
    historyLabel: string;
    historyScores: readonly number[];
    trendLabel: string;
    sections: readonly LeadReviewSection[];
    strengthsLabel: string;
    strengths: string;
    focusLabel: string;
    focus: string;
    scoreGuideLabel: string;
  };
  teamRankings: {
    meta: string;
    rows: readonly TeamRankingRow[];
    currentTeamLabel: string;
    footnote: string;
  };
  challenges: {
    meta: string;
    items: readonly ChallengeItem[];
  };
  learning: {
    meta: string;
    stats: readonly { id: string; value: string; label: string }[];
    modules: readonly LearningModule[];
  };
  badges: {
    meta: string;
    items: readonly BadgeItem[];
  };
  floCash: {
    meta: string;
    balance: number;
    balanceLabel: string;
    earningsLabel: string;
    earnings: readonly FloCashEarning[];
    redeemLabel: string;
    rewards: readonly FloCashReward[];
  };
  scoreGuide: {
    meta: string;
    rules: readonly ScoreRule[];
  };
  recognition: {
    meta: string;
    cards: readonly RecognitionCard[];
  };
  nomination: {
    title: string;
    description: string;
    ctaLabel: string;
  };
  floLabs: {
    title: string;
    badgeLabel: string;
    meta: string;
    description: string;
    rows: readonly FloLabsRow[];
  };
}

export const LEADERBOARD_OVERVIEW_DATA: LeaderboardOverviewData = {
  tabs: [
    { id: "overview", label: "Overview" },
    { id: "rankings", label: "Rankings" },
    { id: "badges", label: "Badges" },
    { id: "challenges", label: "Challenges" },
    { id: "flo-cash", label: "Flo-Cash" },
    { id: "recognition", label: "Recognition" },
  ],
  activeTabId: "overview",
  intern: {
    name: "Claudia Lopez",
    statusLabel: "On track",
    team: "UX Design",
    lead: "",
    asOfDate: "12/8/2026",
  },
  statCards: [
    {
      id: "points-rank",
      label: "Points Rank",
      value: "#4",
      note: "of 39 interns",
    },
    {
      id: "engagement-points",
      label: "Engagement Points",
      value: "3,960",
      note: "+320 this week",
      noteTone: "success",
    },
    {
      id: "badges",
      label: "Badges",
      value: "6/10",
      note: "4 to unlock",
    },
    {
      id: "internship-hours",
      label: "Internship Hours",
      value: "26%",
      note: "128 of 500 hours",
      ringPercent: 26,
    },
  ],
  tracked: {
    meta: "counted by the portal · confirmed by your lead",
    rows: [
      {
        id: "hours",
        label: "Hours logged",
        source: "Flo-Timer",
        percent: 83,
        value: "12.5 / 15h",
        status: "confirmed",
      },
      {
        id: "engagement",
        label: "Engagement points",
        source: "Leaderboard",
        percent: 100,
        value: "+320",
        status: "confirmed",
      },
      {
        id: "tasks",
        label: "Tasks completed",
        source: "Tasks",
        percent: 90,
        value: "9 / 10",
        status: "confirmed",
      },
      {
        id: "meetings",
        label: "Meetings attended",
        source: "Flo-Meetings",
        percent: 80,
        value: "4 / 5",
        status: "open",
      },
      {
        id: "check-in",
        label: "Weekly check-in",
        source: "Check-ins",
        percent: 100,
        value: "Submitted",
        status: "confirmed",
      },
      {
        id: "deliverables",
        label: "Deliverables uploaded",
        source: "Flo-Vault",
        percent: 67,
        value: "2 / 3",
        status: "flagged",
      },
    ],
    legend:
      "Green = lead confirmed. Amber = lead flagged a mistake (note sent). Open = waiting on lead.",
  },
  internshipProgress: {
    meta: "hours track completion · never ranked",
    hoursLogged: 128,
    hoursTotal: 500,
    milestonesSummary: "2 of 6 milestones",
    milestones: [
      { id: "50", hours: "50h", date: "Sep. 2026", state: "complete" },
      { id: "100", hours: "100h", date: "Oct. 2026", state: "complete" },
      { id: "200", hours: "200h", date: "Dec. 2026", state: "current" },
      { id: "300", hours: "300h", date: "Jan. 2027", state: "upcoming" },
      { id: "400", hours: "400h", date: "Mar. 2027", state: "upcoming" },
      { id: "500", hours: "500h", date: "Apr. 2027", state: "upcoming" },
    ],
    note: "Hours show the internship is being completed. They never feed the points ranking: 20 focused hours can outweigh 40 quiet ones.",
  },
  engagement: {
    meta: "points only · this term",
    podium: [
      {
        rank: 1,
        name: "Ceren",
        initials: "CG",
        points: 4820,
        tone: "teal",
      },
      {
        rank: 2,
        name: "Dina",
        initials: "DT",
        points: 4510,
        tone: "pink",
      },
      {
        rank: 3,
        name: "Salih",
        initials: "SF",
        points: 4180,
        tone: "orange",
      },
    ],
    rankings: [
      {
        rank: 4,
        id: "claudia",
        name: "Claudia Lopez",
        initials: "CL",
        tone: "purple",
        team: "UX Design",
        weekPoints: 320,
        points: 3960,
        isCurrentUser: true,
      },
      {
        rank: 5,
        id: "mohamed-abdelmohsen",
        name: "Mohamed Abdelmohsen",
        initials: "MA",
        tone: "green",
        team: "Automation",
        weekPoints: 270,
        points: 3720,
      },
      {
        rank: 6,
        id: "meryll",
        name: "Meryll Robles",
        initials: "MR",
        tone: "blue",
        team: "Data Analytics",
        weekPoints: 240,
        points: 3450,
      },
      {
        rank: 7,
        id: "kendra",
        name: "Kendra Avery",
        initials: "KA",
        tone: "yellow",
        team: "Moodchanger",
        weekPoints: 215,
        points: 3210,
      },
      {
        rank: 8,
        id: "paula",
        name: "Paula Reyes",
        initials: "PR",
        tone: "teal",
        team: "UX Design",
        weekPoints: 190,
        points: 2980,
      },
    ],
    showAllLabel: "Show all 39 interns",
  },
  leadReview: {
    meta: "your team lead's weekly Scorecard",
    overallScore: 3.2,
    overallScale: 4,
    summaryNote: "Plain average of 9 rated items · 1 not observed",
    historyLabel: "Last 3 scorecards",
    historyScores: [2.5, 2.8, 3.1],
    trendLabel: "trending up",
    sections: [
      {
        id: "work",
        label: "Work",
        items: [
          {
            id: "quality",
            label: "Quality of work",
            score: 3,
            status: "Solid",
            statusTone: "neutral",
          },
          {
            id: "impact",
            label: "Impact of contribution",
            score: 3,
            status: "Solid",
            statusTone: "neutral",
          },
          {
            id: "problem-solving",
            label: "Problem-solving",
            score: 3,
            status: "Solid",
            statusTone: "neutral",
          },
          {
            id: "creativity",
            label: "Creativity",
            score: 4,
            status: "Standout",
            statusTone: "success",
          },
        ],
      },
      {
        id: "growth",
        label: "Growth",
        items: [
          {
            id: "initiative",
            label: "Initiative",
            score: 3,
            status: "Solid",
            statusTone: "neutral",
          },
          {
            id: "learning",
            label: "Learning and growth",
            score: 3,
            status: "Solid",
            statusTone: "neutral",
          },
        ],
      },
      {
        id: "people",
        label: "People",
        items: [
          {
            id: "collaboration",
            label: "Collaboration",
            score: 4,
            status: "Standout",
            statusTone: "success",
          },
          {
            id: "communication",
            label: "Communication",
            score: 3,
            status: "Solid",
            statusTone: "neutral",
          },
          {
            id: "mentorship",
            label: "Mentorship",
            score: 0,
            status: "Not observed",
            statusTone: "muted",
          },
          {
            id: "leadership",
            label: "Leadership",
            score: 3,
            status: "Solid",
            statusTone: "neutral",
          },
        ],
      },
    ],
    strengthsLabel: "Strengths",
    strengths: "Clean handoffs all week, and the token naming idea was adopted.",
    focusLabel: "Focus for next week",
    focus: "Share work in progress at stand-up, not only finished pieces.",
    scoreGuideLabel: "Score Guide",
  },
  teamRankings: {
    meta: "sum of each team's engagement points · hours never ranked",
    rows: [
      {
        rank: 1,
        id: "robotics",
        name: "Robotics",
        tone: "blue",
        internCount: 6,
        milestoneCurrent: 4,
        milestoneTotal: 6,
        averagePoints: 3070,
        teamPoints: 18420,
      },
      {
        rank: 2,
        id: "ux-design",
        name: "UX Design",
        tone: "purple",
        internCount: 5,
        milestoneCurrent: 3,
        milestoneTotal: 5,
        averagePoints: 3350,
        teamPoints: 16750,
        isCurrentTeam: true,
      },
      {
        rank: 3,
        id: "automation",
        name: "Automation",
        tone: "teal",
        internCount: 5,
        milestoneCurrent: 3,
        milestoneTotal: 6,
        averagePoints: 2862,
        teamPoints: 14310,
      },
      {
        rank: 4,
        id: "marketing",
        name: "Marketing",
        tone: "orange",
        internCount: 5,
        milestoneCurrent: 3,
        milestoneTotal: 5,
        averagePoints: 2700,
        teamPoints: 13500,
      },
      {
        rank: 5,
        id: "data-analytics",
        name: "Data Analytics",
        tone: "pink",
        internCount: 4,
        milestoneCurrent: 2,
        milestoneTotal: 5,
        averagePoints: 3220,
        teamPoints: 12880,
      },
      {
        rank: 6,
        id: "moodchanger",
        name: "Moodchanger",
        tone: "yellow",
        internCount: 4,
        milestoneCurrent: 2,
        milestoneTotal: 4,
        averagePoints: 2885,
        teamPoints: 11540,
      },
      {
        rank: 7,
        id: "influencer",
        name: "Influencer",
        tone: "lilac",
        internCount: 4,
        milestoneCurrent: 2,
        milestoneTotal: 5,
        averagePoints: 2550,
        teamPoints: 10200,
      },
    ],
    currentTeamLabel: "Your team",
    footnote:
      "Team points add up every member's engagement points. Lead scores and hours are never part of a team's rank.",
  },
  challenges: {
    meta: "bonus on top of task points",
    items: [
      {
        id: "research-sprint",
        title: "Research Sprint",
        description: "Complete 5 research summaries",
        current: 3,
        total: 5,
        percent: 60,
        bonus: 150,
        ends: "ends this week",
      },
      {
        id: "perfect-attendance",
        title: "Perfect Attendance",
        description: "Attend every meeting",
        current: 7,
        total: 9,
        percent: 78,
        bonus: 200,
        ends: "ends this month",
      },
      {
        id: "checklist-clear",
        title: "Checklist Clear",
        description: "Complete 10 checklist items",
        current: 8,
        total: 10,
        percent: 80,
        bonus: 100,
        ends: "ends this week",
      },
    ],
  },
  learning: {
    meta: "time = hours · output = points",
    stats: [
      { id: "hours", value: "128h", label: "toward 500" },
      { id: "points", value: "390", label: "points" },
      { id: "masterclasses", value: "3/8", label: "masterclasses" },
    ],
    modules: [
      {
        id: "onboarding",
        title: "Intern Onboarding",
        hours: "2h",
        points: 130,
        state: "complete",
      },
      {
        id: "design-systems",
        title: "Design Systems 101",
        hours: "3.5h",
        points: 120,
        state: "complete",
      },
      {
        id: "research-methods",
        title: "Research Methods",
        hours: "4h",
        points: 120,
        state: "complete",
      },
      {
        id: "prompt-engineering",
        title: "Prompt Engineering",
        hours: "1.5h",
        points: 20,
        state: "active",
      },
      {
        id: "accessibility",
        title: "Accessibility Standards",
        state: "open",
      },
    ],
  },
  badges: {
    meta: "6 of 10 earned · milestone badges, earned once",
    items: [
      {
        id: "welcome-aboard",
        name: "Welcome Aboard",
        bonus: 100,
        earned: true,
        ringTone: "bronze",
      },
      {
        id: "masterclass-rookie",
        name: "Masterclass Rookie",
        bonus: 75,
        earned: true,
        ringTone: "bronze",
      },
      {
        id: "masterclass-expert",
        name: "Masterclass Expert",
        bonus: 250,
        earned: false,
        ringTone: "muted",
        progress: { current: 3, total: 5 },
      },
      {
        id: "first-research",
        name: "First Research",
        bonus: 50,
        earned: true,
        ringTone: "bronze",
      },
      {
        id: "10-meetings",
        name: "10 Meetings",
        bonus: 50,
        earned: true,
        ringTone: "bronze",
      },
      {
        id: "100-hours",
        name: "100 Hours",
        bonus: 100,
        earned: true,
        ringTone: "silver",
      },
      {
        id: "early-bird",
        name: "Early Bird",
        bonus: 75,
        earned: true,
        ringTone: "silver",
      },
      {
        id: "250-hours",
        name: "250 Hours",
        bonus: 250,
        earned: false,
        ringTone: "muted",
        progress: { current: 128, total: 250 },
      },
      {
        id: "century-club",
        name: "Century Club",
        bonus: 200,
        earned: false,
        ringTone: "muted",
        progress: { current: 64, total: 100 },
      },
      {
        id: "full-term",
        name: "Full Term",
        bonus: 500,
        earned: false,
        ringTone: "muted",
        progress: { current: 128, total: 500 },
      },
    ],
  },
  floCash: {
    meta: "redeem for FloLabs merch",
    balance: 1240,
    balanceLabel: "available FloCash",
    earningsLabel: "How you earned it",
    earnings: [
      { id: "engagement", label: "Engagement points, 320 this week", amount: 320 },
      { id: "achievements", label: "Achievements unlocked, 2", amount: 200 },
      { id: "challenge", label: "Challenge bonus", amount: 150 },
    ],
    redeemLabel: "Redeem",
    rewards: [
      { id: "hoodie", name: "FloLabs Hoodie", cost: 800 },
      { id: "crewneck", name: "UX Team Crewneck", cost: 700 },
      { id: "tank", name: "MoodChanger Tank", cost: 480 },
      { id: "tee", name: "Robotics Tee", cost: 450 },
      { id: "mug", name: "FloLabs Coffee Mug", cost: 260 },
      { id: "mousepad", name: "FloBrain Mousepad", cost: 180 },
    ],
  },
  scoreGuide: {
    meta: "same scale for every intern",
    rules: [
      { id: "checklist", label: "Complete a checklist item", points: 5 },
      { id: "status", label: "Update project status", points: 5 },
      { id: "meeting", label: "Attend a meeting", points: 15 },
      { id: "discussion", label: "Participate in discussion", points: 15 },
      { id: "check-in", label: "Complete weekly check-in", points: 15 },
      { id: "presentation", label: "Give a presentation", points: 20 },
      { id: "brainwrite", label: "Submit reflection brainwrite", points: 20 },
      { id: "mentor-approval", label: "Receive mentor approval", points: 25 },
      { id: "mentor", label: "Mentor someone", points: 30 },
      { id: "deliverable", label: "Upload deliverable or research", points: 30 },
      { id: "training", label: "Finish a training module", points: 50 },
      { id: "masterclass", label: "Finish a masterclass", points: 100 },
    ],
  },
  recognition: {
    meta: "from teammates",
    cards: [
      {
        id: "ceren",
        name: "Ceren Genc",
        initials: "CG",
        tone: "teal",
        headline: "Carried the Robotics sprint",
        quote: "Unblocked the whole team on sensor fusion, twice in one week.",
        nominatedBy: "Salih",
      },
      {
        id: "dina",
        name: "Dina Tarek",
        initials: "DT",
        tone: "pink",
        headline: "Design system saved hours",
        quote: "Shipped reusable tokens everyone now builds on.",
        nominatedBy: "Claudia",
      },
      {
        id: "mohamed",
        name: "Mohamed A.",
        initials: "MA",
        tone: "green",
        headline: "Automation wizard",
        quote: "Cut our deploy time in half with one clever script.",
        nominatedBy: "Meryll",
      },
    ],
  },
  nomination: {
    title: "Peer Nomination",
    description:
      "Recognise someone who went above and beyond. Submitting earns ƒ50 and counts toward your weekly challenge.",
    ctaLabel: "Nominate a Teammate",
  },
  floLabs: {
    title: "FloLabs Commissions",
    badgeLabel: "Coming soon",
    meta: "referral leads, closed sales and commission earned",
    description:
      "Commission tracking is not live yet. Once enabled, referral leads and closed sales will be attributed here automatically.",
    rows: [
      {
        rank: 1,
        id: "mohamed-salah",
        name: "Mohamed Salah",
        initials: "MS",
        tone: "teal",
      },
      {
        rank: 2,
        id: "claudia-lopez",
        name: "Claudia Lopez",
        initials: "CL",
        tone: "pink",
      },
      {
        rank: 3,
        id: "amara-okafor",
        name: "Amara Okafor",
        initials: "AO",
        tone: "orange",
      },
      {
        rank: 4,
        id: "liam-torres",
        name: "Liam Torres",
        initials: "LT",
        tone: "purple",
      },
      {
        rank: 5,
        id: "priya-nair",
        name: "Priya Nair",
        initials: "PN",
        tone: "green",
      },
    ],
  },
};
