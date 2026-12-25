import { useState } from 'react'
import { Link } from 'react-router'
import { useSession } from '../../api/auth'
import { useDeleteProduct } from '../../api/dashboard'
import { useMyProducts } from '../../api/products'
import { PageTitle } from '../../components/page-title'
import { Pager } from '../../components/pager'
import { TableScroll } from '../../components/table-scroll'
import { ViewState } from '../../components/view-state'
import { formatPrice } from '../../lib/format'
import { canModify, hasOwnPrivateProduct } from '../../lib/ownership'
import { PRIVATE_UPLOAD_NOTICE } from '../../lib/private-notice'
import { ProductActions } from './product-actions'

const PAGE_SIZE = 20

export function ProductsPage() {
  const [offset, setOffset] = useState(0)
  const [confirming, setConfirming] = useState<string | null>(null)
  const { session } = useSession()
  const query = useMyProducts(PAGE_SIZE, offset)
  const remove = useDeleteProduct()

  function showPage(next: number) {
    setConfirming(null)
    setOffset(next)
  }

  return (
    <>
      <PageTitle name="Products" />
      <h1 className="font-bold tracking-tight text-3xl">Products</h1>
      <ViewState query={query} empty="No products yet" isEmpty={(page) => page.items.length === 0}>
        {(page) => (
          <>
            {hasOwnPrivateProduct(page.items) && <p className="text-muted">{PRIVATE_UPLOAD_NOTICE}</p>}
            {remove.isError && (
              <p role="alert" className="wrap-anywhere text-danger">
                {remove.error.message}
              </p>
            )}
            <TableScroll label="Your products">
              <table className="w-full text-left">
                <thead className="bg-raised text-sm text-muted">
                  <tr>
                    <th scope="col" className="px-2 py-2 sm:px-3">Product</th>
                    <th scope="col" className="px-2 py-2 sm:px-3 text-right">Price</th>
                    <th scope="col" className="px-2 py-2 sm:px-3 text-right">Stock</th>
                    <th scope="col" className="px-2 py-2 sm:px-3">Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {page.items.map((product) => (
                    <tr key={product.id} className="border-t border-line">
                      <td className="px-2 py-2 sm:px-3">
                        <div className="w-max max-w-26 wrap-anywhere sm:max-w-xs lg:max-w-md">
                          <Link to={`/p/${product.id}`} className="text-accent">
                            {product.title}
                          </Link>
                          {product.visibility === 'private' && (
                            <span className="ml-2 whitespace-nowrap rounded-chip border border-line px-2 py-0.5 text-xs text-muted">
                              Private
                            </span>
                          )}
                        </div>
                      </td>
                      <td className="px-2 py-2 sm:px-3 text-right tabular-nums">{formatPrice(product.price_cents)}</td>
                      <td className="px-2 py-2 sm:px-3 text-right tabular-nums">{product.inventory_count}</td>
                      <td className="px-2 py-2 sm:px-3">
                        {session && canModify(session.user, product) && (
                          <ProductActions
                            product={product}
                            confirming={confirming === product.id}
                            pending={remove.isPending}
                            onAsk={() => {
                              setConfirming(product.id)
                            }}
                            onConfirm={() => {
                              remove.mutate(product.id)
                              setConfirming(null)
                            }}
                          />
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </TableScroll>
            <Pager offset={offset} total={page.total} pageSize={PAGE_SIZE} onOffset={showPage} />
          </>
        )}
      </ViewState>
    </>
  )
}
