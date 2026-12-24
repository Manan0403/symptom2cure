import React from 'react'
import ReactDOM from 'react-dom/client'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import App from './App.jsx'
import AboutSourcesPage from './pages/AboutSourcesPage'
import MateriaMedicaPage from './pages/MateriaMedicaPage'
import MateriaMedicaSearchPage from './pages/MateriaMedicaSearchPage'
import MateriaMedicaComparePage from './pages/MateriaMedicaComparePage'
import CaseRecordsPage from './pages/CaseRecordsPage'
import { CaseWorkspaceProvider } from './features/cases/CaseWorkspaceContext'
import './index.css'

ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <BrowserRouter>
      <CaseWorkspaceProvider>
        <Routes>
          <Route path="/" element={<App />} />
          <Route path="/cases" element={<CaseRecordsPage />} />
          <Route path="/about" element={<AboutSourcesPage />} />
          <Route path="/materia-medica" element={<MateriaMedicaPage />} />
          <Route path="/materia-medica/search" element={<MateriaMedicaSearchPage />} />
          <Route path="/materia-medica/compare" element={<MateriaMedicaComparePage />} />
          <Route path="/materia-medica/:bookCode/:title" element={<MateriaMedicaPage />} />
          <Route path="/mm/:abbreviation" element={<MateriaMedicaPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </CaseWorkspaceProvider>
    </BrowserRouter>
  </React.StrictMode>,
)
