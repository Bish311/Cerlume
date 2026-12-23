import { QueryClientProvider } from '@tanstack/react-query'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { createBrowserRouter, RouterProvider } from 'react-router'
import './index.css'
import { queryClient } from './api/query-client'
import { readTheme, showTheme } from './lib/theme'
import { APP_ROUTES } from './routes/app-routes'

const router = createBrowserRouter(APP_ROUTES)
showTheme(readTheme())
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
