import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import { Toaster } from "./components/ui/sonner";
import Layout from "./components/Layout";
import Login from "./pages/Login";
import Dashboard from "./pages/Dashboard";
import Command from "./pages/Command";
import Jobs from "./pages/Jobs";
import JobDetail from "./pages/JobDetail";
import Agents from "./pages/Agents";
import PrintifyPage from "./pages/Printify";
import Templates from "./pages/Templates";
import Pricing from "./pages/Pricing";
import Marketing from "./pages/Marketing";
import DataPage from "./pages/Data";
import Connections from "./pages/Connections";
import Logs from "./pages/Logs";
import Roadmap from "./pages/Roadmap";

const Guard = ({ children }) => (localStorage.getItem("kzly_token") ? children : <Navigate to="/giris" replace />);

if (localStorage.getItem("kzly_theme") !== "light") document.documentElement.classList.add("dark");

export default function App() {
  return (
    <BrowserRouter>
      <Toaster richColors position="top-right" />
      <Routes>
        <Route path="/giris" element={<Login />} />
        <Route element={<Guard><Layout /></Guard>}>
          <Route path="/" element={<Dashboard />} />
          <Route path="/komut" element={<Command />} />
          <Route path="/gorevler" element={<Jobs />} />
          <Route path="/gorevler/:id" element={<JobDetail />} />
          <Route path="/ajanlar" element={<Agents />} />
          <Route path="/printify" element={<PrintifyPage />} />
          <Route path="/sablonlar" element={<Templates />} />
          <Route path="/kar" element={<Pricing />} />
          <Route path="/pazarlama" element={<Marketing />} />
          <Route path="/veri" element={<DataPage />} />
          <Route path="/baglantilar" element={<Connections />} />
          <Route path="/loglar" element={<Logs />} />
          <Route path="/yol-haritasi" element={<Roadmap />} />
        </Route>
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  );
}
