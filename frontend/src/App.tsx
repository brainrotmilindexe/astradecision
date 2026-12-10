import { Navigate, Route, Routes } from "react-router-dom";
import { Shell } from "./components/Shell";
import Overview from "./pages/Overview";
import Catalog from "./pages/Catalog";
import CatalogObject from "./pages/CatalogObject";
import Explore from "./pages/Explore";
import Orbits from "./pages/Orbits";
import Scenarios from "./pages/Scenarios";
import Asteroids from "./pages/Asteroids";
import AsteroidDetail from "./pages/AsteroidDetail";
import MissionLab from "./pages/MissionLab";
import TradeOffs from "./pages/TradeOffs";
import Robustness from "./pages/Robustness";
import DataAudit from "./pages/DataAudit";
import Methodology from "./pages/Methodology";
import Compare from "./pages/Compare";
import Research from "./pages/Research";
import ResearchStudio from "./pages/ResearchStudio";
import Pipeline from "./pages/Pipeline";
import Tracker from "./pages/Tracker";
import Home from "./pages/Home";
import Learn from "./pages/Learn";
import SearchPage from "./pages/SearchPage";
import Themes from "./pages/Themes";
import Intelligence from "./pages/Intelligence";
import Glossary from "./pages/Glossary";
import Downloads from "./pages/Downloads";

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
