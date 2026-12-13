type Props = {
  tab: string[][]
  title?: string | null
}

function TabDisplay({ tab, title = 'Your Tab' }: Props) {
  return (
    <div className="w-full flex flex-col gap-4">
      {title && <h2 className="text-xl font-semibold text-white">{title}</h2>}
      {tab
        .filter(chunk => chunk.some(line => /\d/.test(line))) // only keep chunks with at least one number
        .map((chunk, i) => (
          <div key={i} className="overflow-x-auto bg-gray-900 rounded-xl p-6">
            {chunk.map((line, j) => (
              <pre key={j} className="text-gray-100 text-sm font-mono leading-6">
                {line}
              </pre>
            ))}
          </div>
        ))}
    </div>
  )
}

export default TabDisplay
