import { useEffect, useRef } from 'react'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import { request } from './api'

type Zone = {
  geozone_id: string
  name: string
  type: string
  center?: [number, number]
  radius_m?: number
  vertices?: [number, number][]
}
type Point = { vehicle_id: string; latitude: number; longitude: number; speed_kmh: number }

export default function MapView() {
  const holder = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (!holder.current) return
    const map = L.map(holder.current).setView([55.75, 37.61], 12)
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; OpenStreetMap contributors',
    }).addTo(map)
    let disposed = false

    request<Point[]>('/gps/points')
      .then((points) => request<Zone[]>('/geozones').then((zones) => ({ points, zones })))
      .then(({ points, zones }) => {
        if (disposed) return
        const latest = new Map<string, Point>()
        points.forEach((p) => latest.set(p.vehicle_id, p))
        latest.forEach((p, id) => {
          L.marker([p.latitude, p.longitude])
            .bindPopup(`${id} — ${p.speed_kmh} км/ч`)
            .addTo(map)
        })
        zones.forEach((zone) => {
          if (zone.type === 'circle' && zone.center) {
            L.circle(zone.center, { radius: zone.radius_m || 500, color: '#22d3ee' })
              .bindPopup(zone.name).addTo(map)
          }
          if (zone.type === 'polygon' && zone.vertices?.length) {
            L.polygon(zone.vertices, { color: '#f59e0b' })
              .bindPopup(zone.name).addTo(map)
          }
        })
      })
      .catch(() => undefined)

    return () => {
      disposed = true
      map.remove()
    }
  }, [])

  return <div className="map" ref={holder} />
}
