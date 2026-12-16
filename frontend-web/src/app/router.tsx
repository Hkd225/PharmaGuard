import * as React from "react";
import { createBrowserRouter, Navigate } from "react-router-dom";
import { AppShell } from "@/components/layout/AppShell";

const DashboardPage = React.lazy(() =>
  import("@/features/dashboard/DashboardPage").then((m) => ({ default: m.DashboardPage })));
const InvestigationsPage = React.lazy(() =>
  import("@/features/investigations/InvestigationsPage").then((m) => ({ default: m.InvestigationsPage })));
const InvestigationDetailPage = React.lazy(() =>
  import("@/features/investigations/InvestigationDetailPage").then((m) => ({ default: m.InvestigationDetailPage })));
const NewInvestigationPage = React.lazy(() =>
  import("@/features/investigations/NewInvestigationPage").then((m) => ({ default: m.NewInvestigationPage })));
const DocumentsPage = React.lazy(() =>
  import("@/features/documents/DocumentsPage").then((m) => ({ default: m.DocumentsPage })));
const DemoCenterPage = React.lazy(() =>
  import("@/features/demo-center/DemoCenterPage").then((m) => ({ default: m.DemoCenterPage })));
const ReviewPage = React.lazy(() =>
  import("@/features/reviews/ReviewPage").then((m) => ({ default: m.ReviewPage })));
const AuditPage = React.lazy(() =>
  import("@/features/audit/AuditPage").then((m) => ({ default: m.AuditPage })));
const HelpPage = React.lazy(() =>
  import("@/features/help/HelpPage").then((m) => ({ default: m.HelpPage })));
const SettingsPage = React.lazy(() =>
  import("@/features/settings/SettingsPage").then((m) => ({ default: m.SettingsPage })));
const NotFoundPage = React.lazy(() =>
  import("@/features/NotFoundPage").then((m) => ({ default: m.NotFoundPage })));

// Production build is served by FastAPI under /app.
const basename = import.meta.env.PROD ? "/app" : "/";

export const router = createBrowserRouter(
  [
    {
      path: "/",
      element: <AppShell />,
      children: [
        { index: true, element: <DashboardPage /> },
        { path: "investigations", element: <InvestigationsPage /> },
        { path: "investigations/new", element: <NewInvestigationPage /> },
        { path: "investigations/:id", element: <InvestigationDetailPage /> },
        { path: "documents", element: <DocumentsPage /> },
        { path: "demo", element: <DemoCenterPage /> },
        { path: "review", element: <ReviewPage /> },
        { path: "audit", element: <AuditPage /> },
        { path: "help", element: <HelpPage /> },
        { path: "settings", element: <SettingsPage /> },
        { path: "index.html", element: <Navigate to="/" replace /> },
        { path: "*", element: <NotFoundPage /> },
      ],
    },
  ],
  { basename },
);
