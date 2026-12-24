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
import { DEFAULT_GRADE_WEIGHTS, useCaseWorkspace } from './features/cases/CaseWorkspaceContext'
import CombinedResults from './features/analysis/CombinedResults'
import RubricEvidence from './features/analysis/RubricEvidence'
import { COMBINED_CODE, bookName } from './features/analysis/books'
import { DEFAULT_SETTING, EMPTY_SETUP, addRubric, addToBasket, changeSetting, combinedRubrics, keepForCombined, mergeOverlap, removeRubric } from './features/analysis/combinedCase'
import { useCombinedAnalysis } from './features/analysis/useCombinedAnalysis'
import { Link } from 'react-router-dom'
import { Sparkles, BookOpen, Layers, Info } from 'lucide-react'

export default function App() {
  const location = useLocation()
  const [status, setStatus] = useState(null)
  const { activeCase, updateActiveCase, updateCase } = useCaseWorkspace()
  const { repertoryCode, weights, basket, resultsData } = activeCase
  const setRepertoryCode = (value) => updateActiveCase({ repertoryCode: value })
  const setWeights = (value) => updateActiveCase((current) => ({ weights: typeof value === 'function' ? value(current.weights) : value }))
  const setBasket = (value) => updateActiveCase((current) => ({ basket: typeof value === 'function' ? value(current.basket) : value }))
  const setResultsData = (value) => updateActiveCase((current) => ({ resultsData: typeof value === 'function' ? value(current.resultsData) : value }))
  const combined = activeCase.combined ?? EMPTY_SETUP
  // In combined mode, choosing a book only changes which chapters are shown.
  const [browseCode, setBrowseCode] = useState(repertoryCode)
  const bookCode = combined.enabled ? browseCode : repertoryCode
  const chosenRubrics = combined.enabled ? combinedRubrics(activeCase) : basket
  const analysis = useCombinedAnalysis(activeCase.id, chosenRubrics.map(({ rubric_id }) => {
    const { importance, mustHave } = combined.settings[rubric_id] ?? DEFAULT_SETTING
    return { rubric_id, importance, eliminative: mustHave }
  }), combined.enabled)
  const [selectedRemedyId, setSelectedRemedyId] = useState(null)
  const [remedyBook, setRemedyBook] = useState(null)
  const [isSearchOpen, setIsSearchOpen] = useState(false)
  const [isDbModalOpen, setIsDbModalOpen] = useState(false)
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    if (location.state?.remedyId) setSelectedRemedyId(Number(location.state.remedyId))
    const rubricId = Number(location.state?.addRubricId)
    const sourceCode = location.state?.repertoryCode || repertoryCode
    if (combined.enabled) {
      if (rubricId > 0) api.rubric(rubricId, sourceCode).then((item) => updateCase(activeCase.id, (current) => addRubric(current, item, sourceCode))).catch((err) => console.error('Could not add repertory rubric:', err))
      return
    }
    if (sourceCode !== repertoryCode) setRepertoryCode(sourceCode)
    if (rubricId > 0) {
      api.rubric(rubricId, sourceCode).then((item) => updateCase(activeCase.id, (current) => addToBasket(current, item, sourceCode))).catch((err) => console.error('Could not add repertory rubric:', err))
    }
  }, [location.key])


  // Load initial engine status through the typed API client.
  useEffect(() => {
    let current = true
    async function fetchStatus() {
      try {
        const next = await api.status(bookCode)
        if (current) setStatus(next)
      } catch (err) {
        console.error('Error fetching status:', err)
      }
    }
    fetchStatus()
    return () => { current = false }
  }, [bookCode])

  // Keyboard shortcut for Command+K and Command+Enter
  useEffect(() => {
    const handleKeyDown = (e) => {
      if ((e.metaKey || e.ctrlKey) && e.key === 'k') {
        e.preventDefault()
        setIsSearchOpen(true)
      }
      if ((e.metaKey || e.ctrlKey) && e.key === 'Enter') {
        if (chosenRubrics.length > 0) {
          e.preventDefault()
          if (combined.enabled) handleShowCombined()
          else handleRepertorize()
        }
      }
    }
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [activeCase, analysis])

  // Helper to add rubric to basket
  const handleAddRubric = async (rubricId, code = bookCode) => {
    if (chosenRubrics.some((item) => item.rubric_id === rubricId)) return

    try {
      const item = await api.rubric(rubricId, code)
      // The reply can arrive after another case was opened, so it goes to the case that asked for it.
      updateCase(activeCase.id, (current) => (combined.enabled ? addRubric : addToBasket)(current, item, code))
    } catch (err) {
      console.error('Failed to add rubric:', err)
    }
  }

  // Helper to remove rubric from basket
  const handleRemoveRubric = (rubricId) => updateActiveCase((current) => removeRubric(current, rubricId))

  // Clear entire basket
  const handleClearBasket = () => {
    setBasket([])
    setResultsData(null)
    if (combined.enabled) updateActiveCase({ combined: { ...EMPTY_SETUP, enabled: true } })
  }

  const scrollToResults = () => setTimeout(() => {
    document.getElementById('repertorization-results')?.scrollIntoView({
      behavior: 'smooth',
      block: 'start'
    })
  }, 100)

  const analysisEntry = (code, rubrics, topRemedies) => ({
    id: globalThis.crypto?.randomUUID?.() ?? `analysis-${Date.now()}`,
    createdAt: new Date().toISOString(),
    kind: 'analysis',
    repertoryCode: code,
    rubrics,
    topRemedies,
  })

  // The combined ranking is already up to date, so this records it in the case and moves to it.
  const handleShowCombined = () => {
    if (analysis.loading) return
    if (analysis.result) {
      const entry = analysisEntry(COMBINED_CODE, chosenRubrics, analysis.result.remedies.slice(0, 5).map((row) => row.remedy.abbrev))
      updateActiveCase((current) => ({ history: [entry, ...current.history] }))
    }
    scrollToResults()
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
      const entry = analysisEntry(repertoryCode, basket, data.remedies.slice(0, 5).map((remedy) => remedy.abbreviation))
      // The reply can arrive after another case or book was opened. It belongs only where it was asked for.
      updateCase(activeCase.id, (current) => current.repertoryCode === repertoryCode && current.basket.length
        ? { resultsData: { ...data, rubrics: basket }, history: [entry, ...current.history] } : {})

      // Smooth scroll down to results section
      scrollToResults()
    } catch (err) {
      console.error('Repertorization error:', err)
    } finally {
      setLoading(false)
    }
  }

  const switchRepertory = (code) => {
    if (combined.enabled) {
      setBrowseCode(code)
      return
    }
    if (code === repertoryCode) return
    updateActiveCase(keepForCombined)
    setBasket([])
    setResultsData(null)
    setRepertoryCode(code)
    setWeights({ ...DEFAULT_GRADE_WEIGHTS })
  }
  const switchMode = (enabled) => {
    if (enabled) setBrowseCode(repertoryCode)
    updateActiveCase((current) => ({ combined: { ...(current.combined ?? EMPTY_SETUP), enabled } }))
  }
  const repertoryTitle = combined.enabled ? 'Kent and Boericke' : repertoryCode === 'KENT' ? 'Kent' : 'Boericke Repertory'
  // The status of a newly chosen book arrives a moment later.
  const gradeMax = (status?.code === repertoryCode ? status.grade_max : null) ?? (repertoryCode === 'KENT' ? 3 : 2)
  const drawerBook = (combined.enabled && remedyBook) || bookCode
  const combinedNote = analysis.error ? 'The ranking could not be calculated. See the message below.'
    : analysis.loading ? 'Changes are being ranked.' : 'The ranking below follows every change. The button also records it in the case.'

  return (
    <div className="min-h-screen bg-paper flex flex-col font-sans selection:bg-sage/15 selection:text-sage">
      
      {/* Header Bar */}
      <Header
        status={status}
        onOpenSearch={() => setIsSearchOpen(true)}
        onOpenDbModal={() => setIsDbModalOpen(true)}
        weights={weights}
        onUpdateWeights={setWeights}
        selectedCount={chosenRubrics.length}
        repertoryCode={bookCode}
        gradeMax={gradeMax}
        showWeights={!combined.enabled}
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
              Browse one repertory at a time. Rank remedies on that book alone, or on Kent and Boericke together.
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
          <fieldset className="mb-4 border-b border-archival pb-4">
            <legend className="font-serif text-sm font-semibold text-ink">Rank remedies on</legend>
            <div className="mt-2 grid gap-2 sm:grid-cols-2">
              {[
                [false, 'One book', 'Uses one repertory and its own grades.'],
                [true, 'Both books combined', 'Uses rubrics from Kent and Boericke in one ranking.'],
              ].map(([enabled, label, note]) => (
                <label key={label} className={`flex cursor-pointer items-start gap-3 rounded-xl border px-4 py-3 focus-within:ring-2 focus-within:ring-sage ${combined.enabled === enabled ? 'border-sage bg-sage-light' : 'border-archival bg-paper-100 hover:bg-paper-200'}`}>
                  <input type="radio" name="ranking-mode" checked={combined.enabled === enabled} onChange={() => switchMode(enabled)} className="mt-1 accent-sage focus:outline-none" />
                  <span><span className="block text-sm font-semibold text-ink">{label}</span><span className="block text-xs text-ink-muted">{note}</span></span>
                </label>
              ))}
            </div>
          </fieldset>
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <h3 className="font-serif text-sm font-semibold text-ink">{combined.enabled ? 'Choose a book to browse' : 'Choose a repertory'}</h3>
              <p className="mt-1 text-xs text-ink-muted">{combined.enabled ? 'Changing the book keeps your chosen rubrics. Add rubrics from either one.' : 'This analysis uses rubrics from one source only. Changing the book clears them.'}</p>
            </div>
            <div className="flex gap-2" role="group" aria-label="Active repertory">
              {[
                ['KENT', 'Kent'],
                ['BOERICKE_REP', 'Boericke'],
              ].map(([code, label]) => (
                <button key={code} type="button" aria-pressed={bookCode === code} onClick={() => switchRepertory(code)}
                  className={`rounded-xl border px-4 py-2 text-sm font-serif font-semibold transition-colors ${bookCode === code ? 'border-sage bg-sage text-paper-50' : 'border-archival bg-paper-100 text-ink-muted hover:bg-paper-200'}`}>
                  {label}
                </button>
              ))}
            </div>
          </div>
          {!combined.enabled && repertoryCode === 'BOERICKE_REP' && <p className="mt-3 rounded-lg bg-paper-100 px-3 py-2 text-xs text-ink-muted">Boericke-only study mode · 2 grades (italic / plain) · no Kent equivalence or hybrid score is implied.</p>}
        </section>

        <section className="mb-6 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-archival bg-paper-100 px-4 py-3">
          <div className="min-w-0"><p className="text-[10px] font-mono uppercase tracking-widest text-sage">Active case</p><p className="truncate text-sm font-semibold text-ink">{activeCase.caseLabel} · {activeCase.patientCode || 'Not assigned'}</p></div>
          <div className="flex items-center gap-2">
            <span className="text-xs text-ink-subtle">{chosenRubrics.length} current rubrics</span>
            <Link to="/cases" className="rounded-lg border border-archival bg-paper-50 px-3 py-2 text-xs font-semibold text-ink hover:border-sage">Manage case</Link>
          </div>
        </section>

        {/* Dual Split Pane: Chapter Navigator (Left) + Case Totality Basket (Right) */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          <div className="lg:col-span-7">
            <ChapterNavigator
              key={bookCode}
              repertoryCode={bookCode}
              onAddRubric={handleAddRubric}
              onRemoveRubric={handleRemoveRubric}
              selectedRubricIds={chosenRubrics.map((b) => b.rubric_id)}
            />
          </div>

          <div className="lg:col-span-5">
            <SymptomBasket
              basket={chosenRubrics}
              onRemoveRubric={handleRemoveRubric}
              onClearBasket={handleClearBasket}
              onRepertorize={combined.enabled ? handleShowCombined : handleRepertorize}
              loading={combined.enabled ? analysis.loading : loading}
              repertoryTitle={repertoryTitle}
              {...(combined.enabled && {
                actionLabel: 'Go to combined ranking',
                loadingLabel: 'Updating the ranking…',
                footerNote: combinedNote,
                renderDetails: (item) => (
                  <RubricEvidence
                    rubric={item}
                    setting={combined.settings[item.rubric_id] ?? DEFAULT_SETTING}
                    checked={analysis.result?.rubrics.find((row) => row.rubric_id === item.rubric_id)}
                    failed={Boolean(analysis.error)}
                    onChange={(change) => updateActiveCase((current) => changeSetting(current, item.rubric_id, change))}
                  />
                ),
              })}
            />
          </div>
        </div>

        {/* Repertorization Results Section */}
        <div id="repertorization-results">
          {combined.enabled && (
            <CombinedResults
              rubrics={chosenRubrics}
              analysis={analysis}
              onMergeOverlap={(removeId, keepId) => updateActiveCase((current) => mergeOverlap(current, removeId, keepId))}
              onSelectRemedy={(id, code) => { setRemedyBook(code); setSelectedRemedyId(id) }}
            />
          )}
          {!combined.enabled && resultsData && (
            <RepertorizationResults
              results={resultsData.remedies}
              rubrics={resultsData.rubrics}
              weights={weights}
              repertoryCode={repertoryCode}
              gradeMax={gradeMax}
              onSelectRemedy={(id) => setSelectedRemedyId(id)}
            />
          )}
        </div>

      </main>

      {/* Footer */}
      <footer className="border-t border-archival bg-paper-100 py-6 mt-16 text-xs text-ink-subtle font-sans">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 flex flex-col sm:flex-row items-center justify-between gap-4">
          <div className="flex items-center gap-2">
            <span className="font-serif font-bold text-ink">{repertoryTitle} · {combined.enabled ? 'combined' : 'single-source'} analysis</span>
            <span>·</span>
            <span>{status?.title || `${bookName(bookCode)} source data`}</span>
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
        onAddRubric={(rubricId) => handleAddRubric(rubricId, drawerBook)}
        repertoryCode={drawerBook}
      />

      {/* OmniSearch Modal (⌘K) */}
      <OmniSearchModal
        isOpen={isSearchOpen}
        onClose={() => setIsSearchOpen(false)}
        onAddRubric={handleAddRubric}
        onRemoveRubric={handleRemoveRubric}
        selectedRubricIds={chosenRubrics.map((b) => b.rubric_id)}
        repertoryCode={bookCode}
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
