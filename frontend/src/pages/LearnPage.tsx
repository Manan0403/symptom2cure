import { GraduationCap } from 'lucide-react'
import { Navigate, Route, Routes } from 'react-router-dom'
import PageHeader from '../components/PageHeader'
import GuidedCase from '../features/learning/GuidedCase'
import { LearningProvider, useLearning } from '../features/learning/LearningContext'
import LearnHome from '../features/learning/LearnHome'
import PracticeCase from '../features/learning/PracticeCase'

function StorageProblem() {
  const { problem } = useLearning()
  if (!problem) return null
  return (
    <p role="alert" className="mb-6 rounded-xl border border-terracotta-border bg-terracotta-light p-3 text-sm leading-6">
      {problem === 'unreadable'
        ? 'The practice saved in this browser could not be read, so this page starts empty. The saved copy stays untouched until you do something in a case, which replaces it.'
        : 'This browser could not save your practice, so it will be lost when you leave these learning pages. Free up browser storage or leave private browsing, then try again.'}
    </p>
  )
}

export default function LearnPage() {
  return (
    <LearningProvider>
      <div className="min-h-screen bg-paper font-sans text-ink">
        <PageHeader title="Learn" subtitle="Practice for students and interns" icon={<GraduationCap className="h-5 w-5" />} />
        <main className="mx-auto max-w-6xl px-4 py-8 sm:px-6 sm:py-12">
          <StorageProblem />
          <Routes>
            <Route index element={<LearnHome />} />
            <Route path="guided" element={<GuidedCase />} />
            <Route path="cases/:caseId" element={<PracticeCase />} />
            <Route path="*" element={<Navigate to="/learn" replace />} />
          </Routes>
        </main>
      </div>
    </LearningProvider>
  )
}
