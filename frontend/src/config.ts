const rawApiUrl = import.meta.env.VITE_API_URL

if (!rawApiUrl) {
  throw new Error(
    "VITE_API_URL is not set. Add it to frontend/.env.development or frontend/.env.local.",
  )
}

export const API_URL = rawApiUrl.replace(/\/+$/, "")
