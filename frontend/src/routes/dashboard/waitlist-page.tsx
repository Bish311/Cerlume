import { useApproveUser, useWaitlist } from '../../api/waitlist'
import { PageTitle } from '../../components/page-title'
import { TableScroll } from '../../components/table-scroll'
import { ViewState } from '../../components/view-state'
import { formatDate } from '../../lib/format'
import { buttonClass } from '../../lib/ui-classes'

const NO_EMAIL = '(no email)'

function emailText(email: string): string {
  return email || NO_EMAIL
}

export function WaitlistPage() {
  const query = useWaitlist()
  const approve = useApproveUser()
  return (
    <div className="flex flex-col gap-6">
      <PageTitle name="Waitlist" />
      <h1 className="font-bold tracking-tight text-3xl">Waitlist</h1>
      {approve.isError && (
        <p role="alert" className="wrap-anywhere text-danger">
          {`Could not approve ${emailText(approve.variables.email)}: ${approve.error.message}`}
        </p>
      )}
      <ViewState query={query} empty="Nobody is waiting" isEmpty={(entries) => entries.length === 0}>
        {(entries) => (
          <TableScroll label="Waitlist">
            <table className="w-full text-left">
              <thead className="bg-raised text-sm text-muted">
                <tr>
                  <th scope="col" className="px-3 py-2">Email</th>
                  <th scope="col" className="px-3 py-2">Signed up</th>
                  <th scope="col" className="px-3 py-2">Actions</th>
                </tr>
              </thead>
              <tbody>
                {entries.map((entry) => (
                  <tr key={entry.id} className="border-t border-line">
                    <td className="px-3 py-2">
                      <div className="w-max max-w-56 wrap-anywhere sm:max-w-xs lg:max-w-md">{emailText(entry.email)}</div>
                    </td>
                    <td className="px-3 py-2 whitespace-nowrap">{formatDate(entry.created_at)}</td>
                    <td className="px-3 py-2">
                      <button
                        type="button"
                        disabled={approve.isPending && approve.variables.id === entry.id}
                        aria-label={`Approve ${emailText(entry.email)}`}
                        onClick={() => {
                          approve.mutate(entry)
                        }}
                        className={buttonClass('secondary', 'sm')}
                      >
                        Approve
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </TableScroll>
        )}
      </ViewState>
    </div>
  )
}
