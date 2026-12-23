import type { RouteObject } from 'react-router'
import { AnalyticsPage } from './dashboard/analytics-page'
import { BrowsePage } from './browse-page'
import { ChatPage } from './chat-page'
import { CrashPage } from './crash-page'
import { AllProductsPage, DepartmentPage } from './department-page'
import { DashboardLayout } from './dashboard/dashboard-layout'
import { EditPage } from './dashboard/edit-page'
import { ProductsPage as DashboardProductsPage } from './dashboard/products-page'
import { UploadPage } from './dashboard/upload-page'
import { WaitlistPage } from './dashboard/waitlist-page'
import { LoginPage } from './login-page'
import { NotFoundPage } from './not-found-page'
import { ProductPage } from './product-page'
import { RequireAdmin } from './require-admin'
import { RequireAuth } from './require-auth'
import { RootLayout } from './root-layout'

export const APP_ROUTES: RouteObject[] = [
  {
    element: <RootLayout />,
    errorElement: <CrashPage />,
    children: [
      { path: '/', element: <BrowsePage /> },
      { path: '/d/:slug', element: <DepartmentPage /> },
      { path: '/all', element: <AllProductsPage /> },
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
      { path: '*', element: <NotFoundPage /> },
    ],
  },
]
