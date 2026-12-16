// Mock data for /leaderboard/recognition, matching the Figma frame.
// The current user is Claudia Lopez, as in the Overview mock.
// TODO(api): replace with the recognition endpoints once they exist.
import type { RecognitionData } from "../types";

export const RECOGNITION_DATA: RecognitionData = {
  asOf: "2026-12-15",
  recognitions: [
    {
      id: "r-ceren",
      recipient: { name: "Ceren Genc", initials: "CG", tone: "teal" },
      title: "Carried the Robotics sprint",
      message: "Unblocked the whole team on sensor fusion, twice in one week.",
      nominatedBy: "Salih",
      sameTeam: false,
      category: "team-impact",
      date: "2026-12-13",
    },
    {
      id: "r-dina",
      recipient: { name: "Dina Tarek", initials: "DT", tone: "pink" },
      title: "Design system saved hours",
      message: "Shipped reusable tokens everyone now builds on.",
      nominatedBy: "Claudia",
      sameTeam: true,
      category: "team-impact",
      date: "2026-12-12",
    },
    {
      id: "r-mohamed",
      recipient: { name: "Mohamed A.", initials: "MA", tone: "green" },
      title: "Automation wizard",
      message: "Cut our deploy time in half with one clever script.",
      nominatedBy: "Meryll",
      sameTeam: false,
      category: "guidance",
      date: "2026-12-11",
    },
    {
      id: "r-claudia",
      recipient: { name: "Claudia Lopez", initials: "CL", tone: "purple", isYou: true },
      title: "Always there to pair",
      message: "Jumped on a call with me twice to untangle the prototype states.",
      nominatedBy: "Paula",
      sameTeam: true,
      category: "availability",
      date: "2026-12-10",
    },
    {
      id: "r-paula",
      recipient: { name: "Paula Reyes", initials: "PR", tone: "green" },
      title: "Brought the energy",
      message: "Kept stand-ups fun during a rough deadline week.",
      nominatedBy: "Dina",
      sameTeam: true,
      category: "motivation",
      date: "2026-12-09",
    },
    {
      id: "r-salih",
      recipient: { name: "Salih Faris", initials: "SF", tone: "orange" },
      title: "Taught me ROS from zero",
      message: "Patient walkthroughs and great notes I still use.",
      nominatedBy: "Kendra",
      sameTeam: false,
      category: "guidance",
      date: "2026-12-08",
    },
  ],
  you: {
    receivedThisTerm: 4,
    nominationsSent: 2,
    floCashEarned: 100,
  },
  mostRecognised: [
    { id: "ceren", name: "Ceren Genc", initials: "CG", tone: "teal", count: 6 },
    { id: "dina", name: "Dina Tarek", initials: "DT", tone: "pink", count: 5 },
    { id: "mohamed", name: "Mohamed A.", initials: "MA", tone: "green", count: 4 },
    { id: "claudia", name: "Claudia Lopez", initials: "CL", tone: "purple", count: 4 },
    { id: "salih", name: "Salih Faris", initials: "SF", tone: "orange", count: 3 },
  ],
};
