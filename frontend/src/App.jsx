// Routes. The landing page and the three auth screens are public; the rest need a login.
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import ProtectedRoute from '@/components/ProtectedRoute'
import AppShell from '@/components/layout/AppShell'
import { AuthProvider } from '@/context/AuthContext'
import EditorFramePreview from '@/pages/EditorFramePreview'
import EditorPage from '@/pages/EditorPage'
import HomePage from '@/pages/HomePage'
import LandingPage from '@/pages/LandingPage'
import LoginPage from '@/pages/Login'
import ResetPasswordPage from '@/pages/ResetPassword'
import RunHistoryPage from '@/pages/RunHistory'
import SignUpPage from '@/pages/Signup'
import StyleGuidePage from '@/pages/StyleGuidePage'

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<LandingPage />} />
          <Route path="/login" element={<LoginPage />} />
          <Route path="/signup" element={<SignUpPage />} />
          <Route path="/reset-password" element={<ResetPasswordPage />} />
          {import.meta.env.DEV && <Route path="/styleguide" element={<StyleGuidePage />} />}
          {import.meta.env.DEV && <Route path="/styleguide/editor" element={<EditorFramePreview />} />}
          <Route element={<ProtectedRoute />}>
            <Route element={<AppShell />}>
              <Route path="/workflows" element={<HomePage />} />
              <Route path="/workflows/:workflowId" element={<EditorPage />} />
              <Route path="/runs" element={<RunHistoryPage />} />
            </Route>
          </Route>
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  )
}