import { useEffect, useRef, useState } from 'react'
import { BookOpen, ChevronRight, Folder, FolderOpen, Search } from 'lucide-react'
import { api, type Chapter, type Rubric } from '../lib/api/client'
import RubricTreeNode from './RubricTreeNode'

interface ChapterNavigatorProps {
  onAddRubric: (rubricId: number) => void
  onRemoveRubric: (rubricId: number) => void
  selectedRubricIds?: number[]
  repertoryCode?: string
}

export default function ChapterNavigator({
  onAddRubric,
  onRemoveRubric,
  selectedRubricIds = [],
  repertoryCode = 'KENT'
}: ChapterNavigatorProps) {
  const [chapters, setChapters] = useState<Chapter[]>([])
  const [selectedChapter, setSelectedChapter] = useState<Chapter | null>(null)
  const [childRubrics, setChildRubrics] = useState<Rubric[]>([])
  const [loading, setLoading] = useState(false)
  const [filterText, setFilterText] = useState('')
  const [loadError, setLoadError] = useState<string | null>(null)
  const latestChapterId = useRef<number | null>(null)

  // Load root chapters on mount (and again when the user presses "Try again")
  async function loadChapters() {
    setLoadError(null)
    try {
      setLoading(true)
      const data = await api.chapters(repertoryCode)
      setChapters(data)
      if (data.length > 0) {
        await handleSelectChapter(data[0])
      } else {
        setSelectedChapter(null)
        setChildRubrics([])
        setLoading(false)
      }
    } catch (err) {
      console.error('Failed to load chapters:', err)
      setLoadError(
        "We couldn't load the repertory chapters. Check that the backend server is running, " +
        'then try again.'
      )
      setLoading(false)
    }
  }

  useEffect(() => {
    loadChapters()
  }, [repertoryCode])

  // Handle selecting a root chapter
  const handleSelectChapter = async (chap: Chapter) => {
    latestChapterId.current = chap.rubric_id
    setSelectedChapter(chap)
    setChildRubrics([])
    setLoadError(null)
    try {
      setLoading(true)
      const data = await api.children(chap.rubric_id, repertoryCode)
      // A slower reply for a chapter the user has already left must not replace the new list.
      if (latestChapterId.current === chap.rubric_id) setChildRubrics(data)
    } catch (err) {
      if (latestChapterId.current !== chap.rubric_id) return
      console.error('Failed to load children:', err)
      setLoadError("We couldn't load rubrics for this chapter. Check the database connection, then try again.")
    } finally {
      if (latestChapterId.current === chap.rubric_id) setLoading(false)
    }
  }

  const filteredChildren = childRubrics.filter((r) =>
    r.name.toLowerCase().includes(filterText.toLowerCase())
  )

  return (
    <div className="bg-paper-50 border border-archival rounded-2xl shadow-paper overflow-hidden flex flex-col h-[520px]">
      
      {/* Navigator Header */}
      <div className="px-4 py-3 border-b border-archival bg-paper-100 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <BookOpen className="w-4 h-4 text-sage" />
          <h2 className="font-serif text-sm font-semibold text-ink">
            {repertoryCode === 'KENT' ? 'Kent Taxonomy Explorer' : 'Boericke Repertory Explorer'}
          </h2>
        </div>
        <span className="text-[11px] font-mono text-ink-subtle">
          {chapters.length} Chapters
        </span>
      </div>

      <div className="grid grid-cols-12 flex-1 min-h-0 divide-x divide-archival">
        
        {/* Column 1: Selected repertory root chapters */}
        <div className="col-span-4 overflow-y-auto p-2 space-y-1 bg-paper-100/50">
          <div className="text-[10px] font-mono uppercase tracking-wider text-ink-subtle px-2 py-1">
            Chapters
          </div>
          {chapters.map((chap) => {
            const isSelected = selectedChapter?.rubric_id === chap.rubric_id
            return (
              <button
                key={chap.rubric_id}
                onClick={() => handleSelectChapter(chap)}
                className={`w-full text-left px-2.5 py-2 rounded-lg text-xs font-serif font-medium transition-all flex items-center justify-between ${
                  isSelected
                    ? 'bg-paper-50 text-sage font-bold shadow-subtle border border-archival'
                    : 'text-ink-muted hover:bg-paper-200/60 hover:text-ink'
                }`}
              >
                <div className="flex items-center gap-1.5 truncate">
                  {isSelected ? (
                    <FolderOpen className="w-3.5 h-3.5 text-sage shrink-0" />
                  ) : (
                    <Folder className="w-3.5 h-3.5 text-ink-subtle shrink-0" />
                  )}
                  <span className="truncate">{chap.name}</span>
                </div>
                <ChevronRight className={`w-3.5 h-3.5 transition-transform ${isSelected ? 'text-sage' : 'text-ink-subtle/50'}`} />
              </button>
            )
          })}
        </div>

        {/* Column 2: Selected Chapter's Child Rubrics */}
        <div className="col-span-8 flex flex-col min-h-0 bg-paper-50">
          
          {/* Quick Filter Bar */}
          <div className="p-2 border-b border-archival bg-paper-50 flex items-center gap-2">
            <Search className="w-3.5 h-3.5 text-ink-subtle ml-1 shrink-0" />
            <input
              type="text"
              value={filterText}
              onChange={(e) => setFilterText(e.target.value)}
              placeholder={`Filter in ${selectedChapter?.name || 'chapter'}...`}
              aria-label={`Filter in ${selectedChapter?.name || 'chapter'}`}
              className="w-full rounded bg-transparent focus-visible:ring-2 focus-visible:ring-sage text-xs text-ink placeholder-ink-subtle focus:outline-none font-sans"
            />
          </div>

          {/* Rubrics List */}
          <div className="flex-1 overflow-y-auto p-2 space-y-1">
            {loadError ? (
              <div role="alert" className="p-6 text-center text-xs font-sans space-y-3">
                <p className="text-terracotta">{loadError}</p>
                <button
                  type="button"
                  onClick={() => void (selectedChapter ? handleSelectChapter(selectedChapter) : loadChapters())}
                  className="px-3 py-1.5 rounded-lg border border-terracotta-border bg-terracotta-light text-terracotta font-medium hover:opacity-90"
                >
                  Try again
                </button>
              </div>
            ) : loading ? (
              <div className="p-6 text-center text-xs text-ink-subtle font-mono">
                Loading rubrics...
              </div>
            ) : filteredChildren.length === 0 ? (
              <div className="p-6 text-center text-xs text-ink-subtle font-sans">
                No rubrics found under this chapter.
              </div>
            ) : (
              <ul className="space-y-1">
                {filteredChildren.map((rubric) => (
                  <RubricTreeNode
                    key={rubric.rubric_id}
                    rubric={rubric}
                    level={1}
                    repertoryCode={repertoryCode}
                    selectedRubricIds={selectedRubricIds}
                    onAddRubric={onAddRubric}
                    onRemoveRubric={onRemoveRubric}
                  />
                ))}
              </ul>
            )}
          </div>
        </div>

      </div>

    </div>
  )
}
