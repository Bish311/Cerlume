import { QueryClientProvider } from '@tanstack/react-query'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { createBrowserRouter, RouterProvider } from 'react-router'
import './index.css'
import { queryClient } from './api/query-client'
import { applyTheme, readTheme } from './lib/theme'
import { AnalyticsPage } from './routes/dashboard/analytics-page'
import { BrowsePage } from './routes/browse-page'
import { ProductPage } from './routes/product-page'
import { RootLayout } from './routes/root-layout'

const router = createBrowserRouter([
  {
    element: <RootLayout />,
    children: [
      { path: '/', element: <BrowsePage /> },
      { path: '/p/:id', element: <ProductPage /> },
      { path: '/dashboard/analytics', element: <AnalyticsPage /> },
    ],
  },
])
applyTheme(readTheme())
const root = document.getElementById('root')

if (root) {
  createRoot(root).render(
    <StrictMode>
      <QueryClientProvider client={queryClient}>
        <RouterProvider router={router} />
      </QueryClientProvider>
    </StrictMode>,
  )
}
