import { QueryClientProvider } from '@tanstack/react-query'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { createBrowserRouter, RouterProvider } from 'react-router'
import './index.css'
import { queryClient } from './api/query-client'
import { applyTheme, readTheme } from './lib/theme'
import { AnalyticsPage } from './routes/dashboard/analytics-page'
import { BrowsePage } from './routes/browse-page'
import { ChatPage } from './routes/chat-page'
import { DashboardLayout } from './routes/dashboard/dashboard-layout'
import { EditPage } from './routes/dashboard/edit-page'
import { ProductsPage as DashboardProductsPage } from './routes/dashboard/products-page'
import { UploadPage } from './routes/dashboard/upload-page'
import { WaitlistPage } from './routes/dashboard/waitlist-page'
import { LoginPage } from './routes/login-page'
import { ProductPage } from './routes/product-page'
import { RequireAdmin } from './routes/require-admin'
import { RequireAuth } from './routes/require-auth'
import { RootLayout } from './routes/root-layout'

const router = createBrowserRouter([
  {
    element: <RootLayout />,
    children: [
      { path: '/', element: <BrowsePage /> },
      { path: '/p/:id', element: <ProductPage /> },
      { path: '/chat', element: <ChatPage /> },
      { path: '/login', element: <LoginPage /> },
      {
        element: <RequireAuth />,
        children: [
          {
            path: '/dashboard',
            element: <DashboardLayout />,
            children: [
              { index: true, element: <DashboardProductsPage /> },
              { path: 'upload', element: <UploadPage /> },
              { path: 'edit/:id', element: <EditPage /> },
              {
                element: <RequireAdmin />,
                children: [
                  { path: 'waitlist', element: <WaitlistPage /> },
                  { path: 'analytics', element: <AnalyticsPage /> },
                ],
              },
            ],
          },
        ],
      },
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
