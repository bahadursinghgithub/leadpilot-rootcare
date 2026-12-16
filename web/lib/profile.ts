/**
 * Portfolio content, taken from the CV. Only work facts are here: no phone number, home address,
 * date of birth or family details, because this site is public.
 * Email and LinkedIn come from env variables (see .env.example), so they are not stored in git.
 */
import { LEADPILOT } from "./routes";

export const PROFILE = {
  name: "Bahadur Singh",
  title: "Senior Data Analyst",
  location: "Bengaluru, India",
  headline: "I turn messy business data into dashboards people actually use.",
  intro:
    "6+ years cleaning, blending and modelling data with Alteryx and SQL Server, and turning it into Power BI and " +
    "Tableau dashboards for HR, retail, pharma and government clients. Now also building AI automation on top of data.",
  email: process.env.NEXT_PUBLIC_CONTACT_EMAIL || "",
  linkedin: process.env.NEXT_PUBLIC_LINKEDIN_URL || "",
  github: "https://github.com/bahadursinghgithub",
};

export const STATS = [
  { value: "6+", label: "years in data analytics" },
  { value: "150+", label: "files read in one Alteryx workflow" },
  { value: "40%", label: "less time to prepare monthly HR data" },
  { value: "2", label: "Alteryx Designer certifications" },
];

export const SKILLS = [
  { group: "Visualisation", items: ["Power BI", "Tableau", "Excel"] },
  { group: "Database", items: ["SQL Server", "Oracle", "PostgreSQL"] },
  { group: "ETL", items: ["Alteryx (workflows, batch macros)", "Data blending", "Data cleaning"] },
  { group: "Programming", items: ["Python", "SAS", "SQL (joins, group by, DML)"] },
  { group: "Analysis", items: ["Statistical analysis", "Trend analysis", "Attrition prediction", "Survey analysis"] },
  { group: "AI automation", items: ["Claude / LLM APIs", "n8n", "FastAPI", "RAG"] },
];

export const EXPERIENCE = [
  { company: "Newgen Technomate", role: "Senior Data Analyst", period: "Jun 2026 – Present" },
  { company: "Omnicom Global Solutions (OGS)", role: "Reporting and Insights Analyst", period: "Dec 2025 – Mar 2026" },
  { company: "Innova Solutions (client: Deloitte)", role: "Senior Data Analyst", period: "Jul 2025 – Dec 2025" },
  { company: "Compact India Solution Pvt Ltd", role: "Data Analyst", period: "Jul 2020 – Jun 2025" },
];

export const CERTIFICATIONS = ["Alteryx Designer Core Certified", "Alteryx Designer Advanced Certified"];

export const EDUCATION = {
  degree: "Bachelor of Engineering, Computer Science",
  school: "Rajiv Gandhi Proudyogiki Vishwavidyalaya",
  period: "2016 – 2020",
};

/** Client work from the CV. Confidential, so there is no code or data to show, only the story. */
export const CASE_STUDIES = [
  {
    title: "HR Analytics — Attrition Model",
    problem: "HR data arrived every month from several systems, and leaders had no early warning on attrition.",
    work: "Alteryx workflows to clean, blend and standardise SQL Server and Oracle data; Python models to predict attrition; Power BI dashboard for HR and management.",
    result: "Monthly data preparation time down by 40%.",
    tools: ["SQL Server", "Alteryx", "Power BI", "Python"],
  },
  {
    title: "Skills, Succession & Development Plans — Pharma",
    problem: "A pharma company needed to see skill trends and ready successors from first-line managers up to the President.",
    work: "Three Tableau dashboards: skill trends (emerging, stable, declining), successor readiness by department and plant, and individual development plans. Data prepared in Alteryx and modelled in SQL Server.",
    result: "One view of performance ratings, strengths and areas to improve, for leadership development.",
    tools: ["SQL Server", "Alteryx", "Tableau"],
  },
  {
    title: "Skill Gap Study 2025–2030 — Indian Mining Sector",
    problem: "The Skill Council for Mining Sector (Ministry of Mining, Government of India) needed to know which skills the industry will lack.",
    work: "Nationwide survey of industry and institutes, processed in Alteryx and SQL Server; Power BI dashboards of skill demand vs supply by NSQF level.",
    result: "Key skill gaps and workforce readiness, by NSQF level.",
    tools: ["SQL Server", "Alteryx", "Power BI"],
  },
  {
    title: "Order to Cash — Retail",
    problem: "A retailer wanted to know how many days customers take to pay invoices after the due date.",
    work: "Alteryx batch macros reading 150+ files into one workflow, cleaning 3 years of history with dynamic transformations; dashboard on payment delays.",
    result: "A dashboard of how many days clients take to pay after the due date.",
    tools: ["SQL Server", "Alteryx", "Tableau", "Python"],
  },
];

export type Project = {
  number: string;
  slug: string;
  href: string;
  title: string;
  tagline: string;
  summary: string;
  highlights: string[];
  tools: string[];
  code: string;
  image: string;
  imageAlt: string;
  note?: string;
};

export const PROJECTS: Project[] = [
  {
    number: "01",
    slug: "leadpilot-rootcare",
    href: LEADPILOT,
    title: "LeadPilot for RootCare",
    tagline: "AI lead assistant with a live funnel dashboard",
    summary:
      "Takes a hair-care customer from free hair test to doctor consultation, order and refills on WhatsApp and web " +
      "chat, scores purchase intent, and never gives medical advice. The dashboard tracks the funnel and the AI cost " +
      "per qualified lead.",
    highlights: ["Live chat demo + funnel dashboard", "8/8 medical safety tests", "Cost per qualified lead tracked daily"],
    tools: ["Python", "FastAPI", "Claude", "n8n", "Postgres", "Next.js"],
    code: "https://github.com/bahadursinghgithub/leadpilot-rootcare",
    image: "/projects/leadpilot-demo.png",
    imageAlt: "LeadPilot live demo: chat on the left, lead score and safety checks on the right",
    note: "RootCare is a fictional brand. Unofficial concept, not affiliated with Waidon.",
  },
];
