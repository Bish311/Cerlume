import { useState } from 'react'
import { Link } from 'react-router'
import { useSession } from '../../api/auth'
import { useDeleteProduct } from '../../api/dashboard'
import { useMyProducts } from '../../api/products'
import { Pager } from '../../components/pager'
import { ViewState } from '../../components/view-state'
import { formatPrice } from '../../lib/format'
import { canModify } from '../../lib/ownership'
import { PRIVATE_UPLOAD_NOTICE } from '../../lib/private-notice'

const PAGE_SIZE = 20
const ACTION_CLASS = 'rounded-chip border border-line px-3 py-1 text-sm'

export function ProductsPage() {
  const [offset, setOffset] = useState(0)
  const [confirming, setConfirming] = useState<string | null>(null)
  const { session } = useSession()
  const query = useMyProducts(PAGE_SIZE, offset)
  const remove = useDeleteProduct()

  return (
    <ViewState query={query} empty="No products yet" isEmpty={(page) => page.items.length === 0}>
      {(page) => (
        <>
          {page.items.some((product) => product.is_mine && product.visibility === 'private') && (
            <p className="text-muted">{PRIVATE_UPLOAD_NOTICE}</p>
          )}
          {remove.isError && (
            <p role="alert" className="text-danger">
              {remove.error.message}
            </p>
          )}
          <table className="w-full text-left">
            <thead className="text-sm text-muted">
              <tr>
                <th scope="col">Product</th>
                <th scope="col">Price</th>
                <th scope="col">Stock</th>
                <th scope="col">Actions</th>
              </tr>
            </thead>
            <tbody>
              {page.items.map((product) => (
                <tr key={product.id} className="border-t border-line">
                  <td className="py-2">
                    <Link to={`/p/${product.id}`} className="text-accent">
                      {product.title}
                    </Link>
                    {product.visibility === 'private' && (
                      <span className="ml-2 rounded-chip border border-line px-2 py-0.5 text-xs text-muted">
                        Private
                      </span>
                    )}
                  </td>
                  <td>{formatPrice(product.price_cents)}</td>
                  <td>{product.inventory_count}</td>
                  <td className="flex gap-2 py-2">
                    {session && canModify(session.user, product) && (
                      <>
                        <Link
                          to={`/dashboard/edit/${product.id}`}
                          aria-label={`Edit ${product.title}`}
                          className={ACTION_CLASS}
                        >
                          Edit
                        </Link>
                        {confirming === product.id ? (
                          <button
                            type="button"
                            disabled={remove.isPending}
                            onClick={() => {
                              remove.mutate(product.id)
                              setConfirming(null)
                            }}
                            className={`${ACTION_CLASS} text-danger`}
                          >
                            Confirm delete
                          </button>
                        ) : (
                          <button
                            type="button"
                            disabled={remove.isPending}
                            aria-label={`Delete ${product.title}`}
                            onClick={() => {
                              setConfirming(product.id)
                            }}
                            className={ACTION_CLASS}
                          >
                            Delete
                          </button>
                        )}
                      </>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <Pager offset={offset} total={page.total} pageSize={PAGE_SIZE} onOffset={setOffset} />
        </>
      )}
    </ViewState>
  )
}
