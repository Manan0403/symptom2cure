import React from 'react'
import ReactDOM from 'react-dom/client'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import App from './App.jsx'
import AboutSourcesPage from './pages/AboutSourcesPage'
import MateriaMedicaPage from './pages/MateriaMedicaPage'
import MateriaMedicaSearchPage from './pages/MateriaMedicaSearchPage'
import MateriaMedicaComparePage from './pages/MateriaMedicaComparePage'
import CaseRecordsPage from './pages/CaseRecordsPage'
import LearnPage from './pages/LearnPage'
import WelcomePage from './pages/WelcomePage'
import ClinicLayout from './features/clinic/ClinicLayout'
import QueuePage from './features/clinic/queue/QueuePage'
import FollowUpsPage from './features/clinic/followups/FollowUpsPage'
import PrescriptionPage from './features/clinic/prescription/PrescriptionPage'
import BillingPage from './features/clinic/billing/BillingPage'
import { PathwayProvider, usePathway } from './features/pathway/PathwayContext'
import PathwayRoute from './features/pathway/PathwayRoute'
import { CASE_STORAGE_KEYS, CaseWorkspaceProvider } from './features/cases/CaseWorkspaceContext'
import './index.css'

// Each side has its own case storage. The key remounts the workspace so cases never carry over.
function PathwayWorkspace({ children }) {
  const { pathway } = usePathway()
  const side = pathway ?? 'practice'
  return <CaseWorkspaceProvider key={side} storageKey={CASE_STORAGE_KEYS[side]}>{children}</CaseWorkspaceProvider>
}

ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <BrowserRouter>
      <PathwayProvider><PathwayWorkspace>
        <Routes>
          <Route path="/" element={<WelcomePage />} />
          <Route path="/repertory" element={<App />} />
          <Route path="/clinic" element={<PathwayRoute pathway="practice"><ClinicLayout /></PathwayRoute>}>
            <Route index element={<QueuePage />} />
            <Route path="follow-ups" element={<FollowUpsPage />} />
            <Route path="prescription/:caseId?" element={<PrescriptionPage />} />
            <Route path="billing/:caseId?" element={<BillingPage />} />
          </Route>
          <Route path="/learn/*" element={<PathwayRoute pathway="learning"><LearnPage /></PathwayRoute>} />
          <Route path="/cases" element={<CaseRecordsPage />} />
          <Route path="/about" element={<AboutSourcesPage />} />
          <Route path="/materia-medica" element={<MateriaMedicaPage />} />
          <Route path="/materia-medica/search" element={<MateriaMedicaSearchPage />} />
          <Route path="/materia-medica/compare" element={<MateriaMedicaComparePage />} />
          <Route path="/materia-medica/:bookCode/:title" element={<MateriaMedicaPage />} />
          <Route path="/mm/:abbreviation" element={<MateriaMedicaPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </PathwayWorkspace></PathwayProvider>
    </BrowserRouter>
  </React.StrictMode>,
)
