import { lazy } from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import { Shell } from "./components/Shell";
import Home from "./pages/Home";

// Each workspace opens on demand so the first page does not download the
// three.js tracker, chart library or research tools it does not use yet.
const Overview = lazy(() => import("./pages/Overview"));
const Catalog = lazy(() => import("./pages/Catalog"));
const CatalogMismatches = lazy(() => import("./pages/CatalogMismatches"));
const CatalogObject = lazy(() => import("./pages/CatalogObject"));
const Explore = lazy(() => import("./pages/Explore"));
const Orbits = lazy(() => import("./pages/Orbits"));
const Scenarios = lazy(() => import("./pages/Scenarios"));
const Asteroids = lazy(() => import("./pages/Asteroids"));
const AsteroidDetail = lazy(() => import("./pages/AsteroidDetail"));
const MissionLab = lazy(() => import("./pages/MissionLab"));
const TradeOffs = lazy(() => import("./pages/TradeOffs"));
const Robustness = lazy(() => import("./pages/Robustness"));
const DataAudit = lazy(() => import("./pages/DataAudit"));
const Methodology = lazy(() => import("./pages/Methodology"));
const Compare = lazy(() => import("./pages/Compare"));
const Research = lazy(() => import("./pages/Research"));
const ResearchStudio = lazy(() => import("./pages/ResearchStudio"));
const Pipeline = lazy(() => import("./pages/Pipeline"));
const Tracker = lazy(() => import("./pages/Tracker"));
const Learn = lazy(() => import("./pages/Learn"));
const SearchPage = lazy(() => import("./pages/SearchPage"));
const Themes = lazy(() => import("./pages/Themes"));
const Intelligence = lazy(() => import("./pages/Intelligence"));
const Glossary = lazy(() => import("./pages/Glossary"));
const Downloads = lazy(() => import("./pages/Downloads"));

export default function App() {
  return (
    <Routes>
      <Route element={<Shell />}>
        <Route index element={<Home />} />
        <Route path="/overview" element={<Overview />} />
        <Route path="/learn" element={<Learn />} />
        <Route path="/search" element={<SearchPage />} />
        <Route path="/themes" element={<Themes />} />
        <Route path="/intelligence" element={<Intelligence />} />
        <Route path="/glossary" element={<Glossary />} />
        <Route path="/downloads" element={<Downloads />} />
        <Route path="/catalog" element={<Catalog />} />
        <Route path="/catalog/mismatches" element={<CatalogMismatches />} />
        <Route path="/catalog/:id" element={<CatalogObject />} />
        <Route path="/explore" element={<Explore />} />
        <Route path="/orbits" element={<Orbits />} />
        <Route path="/asteroids" element={<Asteroids />} />
        <Route path="/asteroids/:id" element={<AsteroidDetail />} />
        <Route path="/tracker" element={<Tracker />} />
        <Route path="/mission-lab" element={<MissionLab />} />
        <Route path="/scenarios" element={<Scenarios />} />
        <Route path="/trade-offs" element={<TradeOffs />} />
        <Route path="/robustness" element={<Robustness />} />
        <Route path="/data-audit" element={<DataAudit />} />
        <Route path="/methodology" element={<Methodology />} />
        <Route path="/compare" element={<Compare />} />
        <Route path="/research" element={<Research />} />
        <Route path="/research-studio" element={<ResearchStudio />} />
        <Route path="/pipeline" element={<Pipeline />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  );
}
