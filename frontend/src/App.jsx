import React, { useState, useEffect } from 'react'
import { useLocation } from 'react-router-dom'
import Header from './components/Header'
import ChapterNavigator from './components/ChapterNavigator'
import SymptomBasket from './components/SymptomBasket'
import RepertorizationResults from './components/RepertorizationResults'
import MateriaMedicaDrawer from './components/MateriaMedicaDrawer'
import OmniSearchModal from './components/OmniSearchModal'
import DatabaseModal from './components/DatabaseModal'
import { api } from './lib/api/client'
import { useCaseWorkspace } from './features/cases/CaseWorkspaceContext'
import { Link } from 'react-router-dom'
import { Sparkles, BookOpen, Layers, Info } from 'lucide-react'

export default function App() {
  const location = useLocation()
  const [status, setStatus] = useState(null)
  const { activeCase, updateActiveCase } = useCaseWorkspace()
  const { repertoryCode, weights, basket, resultsData } = activeCase
  const setRepertoryCode = (value) => updateActiveCase({ repertoryCode: value })
  const setWeights = (value) => updateActiveCase((current) => ({ weights: typeof value === 'function' ? value(current.weights) : value }))
  const setBasket = (value) => updateActiveCase((current) => ({ basket: typeof value === 'function' ? value(current.basket) : value }))
  const setResultsData = (value) => updateActiveCase((current) => ({ resultsData: typeof value === 'function' ? value(current.resultsData) : value }))
  const [selectedRemedyId, setSelectedRemedyId] = useState(null)
  const [isSearchOpen, setIsSearchOpen] = useState(false)
  const [isDbModalOpen, setIsDbModalOpen] = useState(false)
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    if (location.state?.remedyId) setSelectedRemedyId(Number(location.state.remedyId))
    const rubricId = Number(location.state?.addRubricId)
    const sourceCode = location.state?.repertoryCode || repertoryCode
    if (sourceCode !== repertoryCode) setRepertoryCode(sourceCode)
    if (rubricId > 0) {
      api.rubric(rubricId, sourceCode).then((item) => setBasket((current) => current.some((row) => row.rubric_id === item.rubric_id) ? current : [...current, item])).catch((err) => console.error('Could not add repertory rubric:', err))
    }
  }, [location.key])


  // Load initial engine status through the typed API client.
  useEffect(() => {
    async function fetchStatus() {
      try {
        setStatus(await api.status(repertoryCode))
      } catch (err) {
        console.error('Error fetching status:', err)
      }
    }
    fetchStatus()
  }, [repertoryCode])

  // Keyboard shortcut for Command+K and Command+Enter
  useEffect(() => {
    const handleKeyDown = (e) => {
      if ((e.metaKey || e.ctrlKey) && e.key === 'k') {
        e.preventDefault()
        setIsSearchOpen(true)
      }
      if ((e.metaKey || e.ctrlKey) && e.key === 'Enter') {
        if (basket.length > 0) {
          e.preventDefault()
          handleRepertorize()
        }
      }
    }
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [basket, weights])

  // Helper to add rubric to basket
  const handleAddRubric = async (rubricId) => {
    if (basket.some((item) => item.rubric_id === rubricId)) return

    try {
      const item = await api.rubric(rubricId, repertoryCode)
      setBasket((prev) => [...prev, item])
    } catch (err) {
      console.error('Failed to add rubric:', err)
    }
  }

  // Helper to remove rubric from basket
  const handleRemoveRubric = (rubricId) => {
    setBasket((prev) => prev.filter((item) => item.rubric_id !== rubricId))
  }

  // Clear entire basket
  const handleClearBasket = () => {
    setBasket([])
    setResultsData(null)
  }

  // Execute repertorization
  const handleRepertorize = async () => {
    if (basket.length === 0) return
    setLoading(true)
    try {
      const data = await api.repertorize(
        basket.map((item) => item.rubric_id),
        weights,
        repertoryCode,
      )
      setResultsData({ ...data, rubrics: basket })
      const entry = {
        id: globalThis.crypto?.randomUUID?.() ?? `analysis-${Date.now()}`,
        createdAt: new Date().toISOString(),
        kind: 'analysis',
        repertoryCode,
        rubrics: basket,
        topRemedies: data.remedies.slice(0, 5).map((remedy) => remedy.abbreviation),
      }
      updateActiveCase((current) => ({ history: [entry, ...current.history] }))

      // Smooth scroll down to results section
      setTimeout(() => {
        document.getElementById('repertorization-results')?.scrollIntoView({
          behavior: 'smooth',
          block: 'start'
        })
      }, 100)
    } catch (err) {
      console.error('Repertorization error:', err)
    } finally {
      setLoading(false)
    }
  }

  const switchRepertory = (code) => {
    if (code === repertoryCode) return
    setBasket([])
    setResultsData(null)
    setRepertoryCode(code)
    setWeights(code === 'KENT' ? { 1: 3, 2: 2, 3: 1 } : { 1: 1, 2: 2, 3: 3 })
  }
  const repertoryTitle = repertoryCode === 'KENT' ? 'Kent' : 'Boericke Repertory'

  return (
    <div className="min-h-screen bg-paper flex flex-col font-sans selection:bg-sage/15 selection:text-sage">
      
      {/* Header Bar */}
      <Header
        status={status}
        onOpenSearch={() => setIsSearchOpen(true)}
        onOpenDbModal={() => setIsDbModalOpen(true)}
        weights={weights}
        onUpdateWeights={setWeights}
        selectedCount={basket.length}
        repertoryCode={repertoryCode}
        gradeMax={status?.grade_max ?? (repertoryCode === 'KENT' ? 3 : 2)}
      />

      {/* Main Container */}
      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-6 sm:py-8">
        
        {/* Editorial Welcome Banner */}
        <div className="mb-6 pb-6 border-b border-archival flex flex-col md:flex-row md:items-end justify-between gap-4">
          <div>
            <span className="font-mono text-xs uppercase tracking-widest text-sage font-bold">
              Classical Homeopathic Methodology
            </span>
            <h2 className="font-serif text-2xl sm:text-3xl font-bold text-ink mt-1 tracking-tight">
              Repertory Study & Remedy Coverage
            </h2>
            <p className="text-xs sm:text-sm text-ink-muted mt-1 max-w-2xl font-sans leading-relaxed">
              Browse one repertory at a time. Rankings use that source's grades; cross-repertory hybrid grading is still in progress.
            </p>
          </div>

          <div className="flex items-center gap-2 text-xs font-mono text-ink-subtle">
            <span className="px-2.5 py-1 rounded-lg bg-paper-100 border border-archival">
              {status?.total_rubrics ?? '—'} Rubrics
            </span>
            <span className="px-2.5 py-1 rounded-lg bg-paper-100 border border-archival">
              {status?.total_remedies ?? '—'} Remedies
            </span>
          </div>
        </div>

        <section className="mb-6 rounded-2xl border border-archival bg-paper-50 p-4 sm:p-5" aria-label="Choose repertory">
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <h3 className="font-serif text-sm font-semibold text-ink">Choose a repertory</h3>
              <p className="mt-1 text-xs text-ink-muted">Each analysis uses rubrics from one source only. Boericke has not yet been cross-mapped to Kent.</p>
            </div>
            <div className="flex gap-2" role="group" aria-label="Active repertory">
              {[
                ['KENT', 'Kent'],
                ['BOERICKE_REP', 'Boericke'],
              ].map(([code, label]) => (
                <button key={code} type="button" aria-pressed={repertoryCode === code} onClick={() => switchRepertory(code)}
                  className={`rounded-xl border px-4 py-2 text-sm font-serif font-semibold transition-colors ${repertoryCode === code ? 'border-sage bg-sage text-paper-50' : 'border-archival bg-paper-100 text-ink-muted hover:bg-paper-200'}`}>
                  {label}
                </button>
              ))}
            </div>
          </div>
          {repertoryCode === 'BOERICKE_REP' && <p className="mt-3 rounded-lg bg-paper-100 px-3 py-2 text-xs text-ink-muted">Boericke-only study mode · 2 grades (italic / plain) · no Kent equivalence or hybrid score is implied.</p>}
        </section>

        <section className="mb-6 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-archival bg-paper-100 px-4 py-3">
          <div className="min-w-0"><p className="text-[10px] font-mono uppercase tracking-widest text-sage">Active case</p><p className="truncate text-sm font-semibold text-ink">{activeCase.caseLabel} · {activeCase.patientCode || 'Not assigned'}</p></div>
          <div className="flex items-center gap-2">
            <span className="text-xs text-ink-subtle">{basket.length} current rubrics</span>
            <Link to="/cases" className="rounded-lg border border-archival bg-paper-50 px-3 py-2 text-xs font-semibold text-ink hover:border-sage">Manage case</Link>
          </div>
        </section>

        {/* Dual Split Pane: Chapter Navigator (Left) + Case Totality Basket (Right) */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          <div className="lg:col-span-7">
            <ChapterNavigator
              key={repertoryCode}
              repertoryCode={repertoryCode}
              onAddRubric={handleAddRubric}
              onRemoveRubric={handleRemoveRubric}
              selectedRubricIds={basket.map((b) => b.rubric_id)}
            />
          </div>

          <div className="lg:col-span-5">
            <SymptomBasket
              basket={basket}
              onRemoveRubric={handleRemoveRubric}
              onClearBasket={handleClearBasket}
              onRepertorize={handleRepertorize}
              loading={loading}
              repertoryTitle={repertoryTitle}
            />
          </div>
        </div>

        {/* Repertorization Results Section */}
        <div id="repertorization-results">
          {resultsData && (
            <RepertorizationResults
              results={resultsData.remedies}
              rubrics={resultsData.rubrics}
              weights={weights}
              repertoryCode={repertoryCode}
              gradeMax={status?.grade_max ?? (repertoryCode === 'KENT' ? 3 : 2)}
              onSelectRemedy={(id) => setSelectedRemedyId(id)}
            />
          )}
        </div>

      </main>

      {/* Footer */}
      <footer className="border-t border-archival bg-paper-100 py-6 mt-16 text-xs text-ink-subtle font-sans">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 flex flex-col sm:flex-row items-center justify-between gap-4">
          <div className="flex items-center gap-2">
            <span className="font-serif font-bold text-ink">{repertoryTitle} · single-source analysis</span>
            <span>·</span>
            <span>{status?.title || `${repertoryTitle} source data`}</span>
          </div>
          <div className="font-mono text-[11px]">
            <Link to="/about" className="font-sans text-ink-muted underline underline-offset-2 hover:text-ink">About &amp; Sources</Link>
          </div>
        </div>
      </footer>

      {/* Slide-over Materia Medica Drawer */}
      <MateriaMedicaDrawer
        remedyId={selectedRemedyId}
        onClose={() => setSelectedRemedyId(null)}
        onAddRubric={handleAddRubric}
        repertoryCode={repertoryCode}
      />

      {/* OmniSearch Modal (⌘K) */}
      <OmniSearchModal
        isOpen={isSearchOpen}
        onClose={() => setIsSearchOpen(false)}
        onAddRubric={handleAddRubric}
        onRemoveRubric={handleRemoveRubric}
        selectedRubricIds={basket.map((b) => b.rubric_id)}
        repertoryCode={repertoryCode}
      />

      {/* Database Modal */}
      <DatabaseModal
        isOpen={isDbModalOpen}
        onClose={() => setIsDbModalOpen(false)}
        status={status}
      />

    </div>
  )
}
