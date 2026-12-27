import GLib from "gi://GLib"
import Gio from "gi://Gio"
import { createComputed, createState } from "ags"

export type BtPhase = "connected" | "on" | "off" | "busy"

const TICK_MS = 3000
const CTL_TIMEOUT_MS = 2000

const [phase, setPhase] = createState<BtPhase>("off")
const [connectedName, setConnectedName] = createState("")
const [activeSnap, setActiveSnap] = createState(false)

let tickSource: number | null = null
let ctlInFlight = false
let probing = false

// Sin adaptador, bluetoothd no corre y `bluetoothctl` espera para siempre. Nunca
// llamarlo en forma sincrónica: bloquea el hilo de GTK y la barra no aparece.
function runCtl(args: string[]): Promise<string> {
  return new Promise((resolve) => {
    try {
      const proc = Gio.Subprocess.new(
        ["bluetoothctl", ...args],
        Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_SILENCE,
      )
      let killer: number | null = GLib.timeout_add(GLib.PRIORITY_DEFAULT, CTL_TIMEOUT_MS, () => {
        killer = null
        proc.force_exit()
        return GLib.SOURCE_REMOVE
      })
      proc.communicate_utf8_async(null, null, (_p, res) => {
        if (killer !== null) GLib.source_remove(killer)
        try {
          const [, stdout] = proc.communicate_utf8_finish(res)
          resolve(stdout ?? "")
        } catch {
          resolve("")
        }
      })
    } catch {
      resolve("")
    }
  })
}

export async function probeBluetooth(): Promise<{ powered: boolean; connected: string }> {
  // /sys/class/bluetooth es la misma condición que usa bluetooth.service
  if (!GLib.file_test("/sys/class/bluetooth", GLib.FileTest.IS_DIR)) {
    return { powered: false, connected: "" }
  }
  const powered = (await runCtl(["show"])).includes("Powered: yes")
  if (!powered) return { powered: false, connected: "" }

  // Formato: Device MAC DeviceName
  const [first = ""] = (await runCtl(["devices", "Connected"])).trim().split("\n")
  return { powered: true, connected: first.replace(/^Device\s+[0-9A-Fa-f:]+\s+/, "").trim() }
}

async function reconcile(): Promise<void> {
  if (probing) return
  probing = true
  const { powered, connected } = await probeBluetooth()
  probing = false
  setActiveSnap(powered)
  setConnectedName(connected)

  if (ctlInFlight) {
    setPhase("busy")
    return
  }

  if (powered) {
    setPhase(connected ? "connected" : "on")
  } else {
    setPhase("off")
  }
}

export function startBluetoothWatch(): void {
  if (tickSource !== null) return
  reconcile()
  tickSource = GLib.timeout_add(GLib.PRIORITY_DEFAULT, TICK_MS, () => {
    reconcile()
    return GLib.SOURCE_CONTINUE
  })
}

export function toggleBluetooth(): void {
  if (ctlInFlight) return
  ctlInFlight = true
  setPhase("busy")

  try {
    const proc = Gio.Subprocess.new(
      ["/home/kodex/.local/bin/hypr-bluetooth-toggle"],
      Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_PIPE,
    )
    proc.communicate_utf8_async(null, null, (_p, res) => {
      ctlInFlight = false
      try {
        proc.communicate_utf8_finish(res)
      } catch {}
      reconcile()
    })
  } catch {
    ctlInFlight = false
    reconcile()
  }
}

export const bluetoothIconOn = createComputed(() => {
  void activeSnap()
  return activeSnap()
})

export const bluetoothLabel = createComputed(() => {
  void phase()
  void connectedName()
  const p = phase()
  const dev = connectedName()
  if (p === "busy") return "Bluetooth…"
  if (p === "connected") return dev || "Bluetooth ON"
  if (p === "on") return "Bluetooth ON"
  return "Bluetooth OFF"
})

export const bluetoothTip = createComputed(() => {
  void phase()
  void connectedName()
  const p = phase()
  const dev = connectedName()
  if (p === "busy") return "Bluetooth · conmutando estado…"
  if (p === "connected") return `Bluetooth · Conectado a ${dev} — clic para alternar`
  if (p === "on") return "Bluetooth · Encendido (sin conexión) — clic para apagar"
  return "Bluetooth · Apagado — clic para encender"
})

export const bluetoothRowClass = createComputed(() => {
  void phase()
  const p = phase()
  switch (p) {
    case "connected":
      return "SystemMenu-row bluetooth connected"
    case "on":
      return "SystemMenu-row bluetooth on"
    case "busy":
      return "SystemMenu-row bluetooth busy"
    case "off":
    default:
      return "SystemMenu-row bluetooth off"
  }
})

startBluetoothWatch()
