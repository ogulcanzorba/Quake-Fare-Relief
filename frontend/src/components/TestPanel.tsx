import { useState } from "react"

interface Props {
  routeLabel: string
  onAddMock: (magnitude: number) => Promise<void>
  onClearMock: () => Promise<void>
}

export function TestPanel({ routeLabel, onAddMock, onClearMock }: Props) {
  const [magnitude, setMagnitude] = useState(6.0)
  const [busy, setBusy] = useState(false)

  const runAdd = async () => {
    setBusy(true)
    try {
      await onAddMock(magnitude)
    } finally {
      setBusy(false)
    }
  }

  const runClear = async () => {
    setBusy(true)
    try {
      await onClearMock()
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="rounded-lg border border-dashed border-amber-400 bg-amber-50 p-4 dark:border-amber-700 dark:bg-amber-950/20">
      <p className="mb-2 text-xs font-medium uppercase tracking-wide text-amber-700 dark:text-amber-500">
        🧪 Test modu — gerçek AFAD verisi değil
      </p>
      <p className="mb-3 text-sm text-gray-600 dark:text-gray-400">
        {routeLabel} için sahte bir deprem enjekte ederek indirim motorunun canlı tepkisini izleyebilirsin.
        Bu veri diğer kullanıcılarla veya gerçek deprem verisiyle asla karışmaz; istediğin an temizleyebilirsin.
      </p>
      <div className="flex flex-wrap items-center gap-3">
        <label className="flex items-center gap-2 text-sm text-gray-700 dark:text-gray-300">
          Büyüklük
          <input
            type="number"
            min={1}
            max={9}
            step={0.1}
            value={magnitude}
            onChange={(e) => setMagnitude(Number(e.target.value))}
            className="w-20 rounded border border-gray-300 px-2 py-1 dark:border-gray-600 dark:bg-gray-800"
          />
        </label>
        <button
          onClick={runAdd}
          disabled={busy}
          className="rounded-full bg-amber-600 px-4 py-1.5 text-sm font-medium text-white transition hover:bg-amber-700 disabled:opacity-50"
        >
          Mock deprem ekle
        </button>
        <button
          onClick={runClear}
          disabled={busy}
          className="rounded-full bg-gray-200 px-4 py-1.5 text-sm font-medium text-gray-700 transition hover:bg-gray-300 disabled:opacity-50 dark:bg-gray-700 dark:text-gray-200 dark:hover:bg-gray-600"
        >
          Testi temizle
        </button>
      </div>
    </div>
  )
}
