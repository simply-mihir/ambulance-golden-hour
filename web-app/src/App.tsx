import { Suspense, lazy } from "react";
import { ErrorNote, Skeleton } from "./components/ui";
import { Shell } from "./components/Shell";
import { get, useAsync, type Meta } from "./lib/api";
import { ControlsProvider, useControls } from "./lib/controls";
import { Algorithms } from "./pages/Algorithms";
import { Capability } from "./pages/Capability";
import { Hospitals } from "./pages/Hospitals";
import { Overview } from "./pages/Overview";
import { Report } from "./pages/Report";
import { Siting } from "./pages/Siting";
import { Wards } from "./pages/Wards";

const Assumptions = lazy(() => import("./pages/Assumptions").then((m) => ({ default: m.Assumptions })));

function Page() {
  const { page } = useControls();
  return { overview: <Overview />, siting: <Siting />, wards: <Wards />, hospitals: <Hospitals />, capability: <Capability />, algorithms: <Algorithms />, report: <Report />, assumptions: <Suspense fallback={<Skeleton className="h-96 rounded-[1.75rem]" />}><Assumptions /></Suspense> }[page];
}

export default function App() {
  const meta = useAsync(() => get<Meta>("/api/v1/meta"), []);
  if (meta.error) {
    return <div className="mx-auto max-w-xl p-8 text-white"><ErrorNote message={`${meta.error}. Start the API with: uvicorn src.api.app:app`} onRetry={() => location.reload()} /></div>;
  }
  if (!meta.data) {
    return <div className="mx-auto max-w-[1400px] p-6"><Skeleton className="h-[70dvh] rounded-[2rem]" /></div>;
  }
  return (
    <ControlsProvider meta={meta.data}>
      <Shell><Page /></Shell>
    </ControlsProvider>
  );
}
