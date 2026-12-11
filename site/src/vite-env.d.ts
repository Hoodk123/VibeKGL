/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_API_URL?: string
  readonly VITE_MAPBOX_TOKEN?: string
  /** Optional: where the "For hosts" links point. Defaults to the VibeKGL Workpeg workspace. */
  readonly VITE_HOST_URL?: string
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}
