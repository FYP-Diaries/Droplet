// Routes. The landing page and the three auth screens are public; the rest need a login.
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import ProtectedRoute from '@/components/ProtectedRoute'
import AppShell from '@/components/layout/AppShell'
import { AuthProvider } from '@/context/AuthContext'
import ConnectedApps from '@/pages/ConnectedApps'
import Dashboard from '@/pages/Dashboard'
import Editor from '@/pages/Editor'
import EditorFramePreview from '@/pages/dev/EditorFramePreview'
import FormDrawerPreview from '@/pages/dev/FormDrawerPreview'
import LandingPage from '@/pages/LandingPage'
import LoginPage from '@/pages/Login'
import ResetPasswordPage from '@/pages/ResetPassword'
import RunDetailsPage from '@/pages/RunDetails'
import RunHistoryPage from '@/pages/RunHistory'
import SignUpPage from '@/pages/Signup'
import StyleGuidePage from '@/pages/dev/StyleGuidePage'
import Home from '@/pages/Home'
import TrelloReturn from '@/pages/TrelloReturn'
import Welcome from '@/pages/Welcome'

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
          {import.meta.env.DEV && <Route path="/styleguide/form" element={<FormDrawerPreview />} />}
          <Route element={<ProtectedRoute />}>
            {/* The welcome questions after sign-up: full screen, no top bar. */}
            <Route path="/welcome" element={<Welcome />} />
            <Route element={<AppShell />}>
              <Route path="/home" element={<Home />} />
              <Route path="/workflows" element={<Dashboard />} />
              <Route path="/workflows/:workflowId" element={<Editor />} />
              <Route path="/runs" element={<RunHistoryPage />} />
              <Route path="/runs/:logId" element={<RunDetailsPage />} />
              <Route path="/apps" element={<ConnectedApps />} />
              <Route path="/apps/trello" element={<TrelloReturn />} />
            </Route>
          </Route>
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  )
}