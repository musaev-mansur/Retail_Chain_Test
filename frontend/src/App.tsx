import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'

import { AppLayout } from './app/AppLayout'
import { AdaptationPage } from './pages/AdaptationPage'
import { AutomationPage } from './pages/AutomationPage'
import { ShopPage } from './pages/ShopPage'

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<AppLayout />}>
          <Route index element={<ShopPage />} />
          <Route path="automation" element={<AutomationPage />} />
          <Route path="adaptation" element={<AdaptationPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </BrowserRouter>
  )
}
