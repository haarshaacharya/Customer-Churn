import { EmptyState } from './EmptyState';

export function Table({
  columns = [],
  data = [],
  keyField = 'id',
  emptyTitle = 'No records found',
  emptyDescription = 'There is no data to display right now.',
}) {
  if (!data || data.length === 0) {
    return <EmptyState title={emptyTitle} description={emptyDescription} />;
  }

  return (
    <div className="overflow-x-auto rounded-xl border border-[#263247]">
      <table className="min-w-full divide-y divide-[#263247] text-left text-sm">
        <thead className="bg-[#192337]">
          <tr>
            {columns.map((col) => (
              <th
                key={col.key}
                className="whitespace-nowrap px-4 py-3 text-[11px] font-semibold uppercase tracking-wider text-[#94A3B8]"
              >
                {col.label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-[#263247] bg-[#141B2B]">
          {data.map((row, idx) => (
            <tr
              key={row[keyField] ?? idx}
              className="transition-colors hover:bg-[#192337]/70"
            >
              {columns.map((col) => (
                <td
                  key={col.key}
                  className="whitespace-nowrap px-4 py-3.5 text-[#E2E8F0]"
                >
                  {col.render ? col.render(row) : row[col.key]}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
