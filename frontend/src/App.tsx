import React from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AppLayout } from "./layouts/AppLayout";
import { HomePage } from "./pages/HomePage";
import { ExploreBanksPage } from "./pages/ExploreBanksPage";
import { BankHealthPage } from "./pages/BankHealthPage";
import { AiPredictionsPage } from "./pages/AiPredictionsPage";
import { CompareBanksPage } from "./pages/CompareBanksPage";
import { RankingsPage } from "./pages/RankingsPage";
import { NewsSentimentPage } from "./pages/NewsSentimentPage";
import { EarlyWarningsPage } from "./pages/EarlyWarningsPage";
import { ReportsPage } from "./pages/ReportsPage";
import { SettingsPage } from "./pages/SettingsPage";

export function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<AppLayout />}>
          <Route path="/" element={<HomePage />} />
          <Route path="/explore" element={<ExploreBanksPage />} />
          <Route path="/health" element={<BankHealthPage />} />
          <Route path="/health/:bankName" element={<BankHealthPage />} />
          <Route path="/predictions" element={<AiPredictionsPage />} />
          <Route path="/compare" element={<CompareBanksPage />} />
          <Route path="/rankings" element={<RankingsPage />} />
          <Route path="/news" element={<NewsSentimentPage />} />
          <Route path="/warnings" element={<EarlyWarningsPage />} />
          <Route path="/reports" element={<ReportsPage />} />
          <Route path="/settings" element={<SettingsPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}

export default App;

