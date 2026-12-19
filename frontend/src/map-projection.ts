export type Bounds = readonly [west: number, south: number, east: number, north: number];
type Point = readonly [number, number];

export function pixelInBounds(
  longitude: number, latitude: number, [west, south, east, north]: Bounds, width: number, height: number,
): Point {
  return [(longitude - west) / (east - west) * width, (north - latitude) / (north - south) * height];
}

export type Position = { latitude: number; longitude: number };

export function project({ latitude, longitude }: Position): Point {
  const phi = latitude * Math.PI / 180;
  const mercator = Math.asinh(Math.tan(phi)) / Math.PI;
  return pixelInBounds(longitude, mercator, [-180, -1, 180, 1], 256, 256);
}

export function unproject(x: number, y: number): Position {
  return {
    longitude: x * 360 / 256 - 180,
    latitude: Math.atan(Math.sinh(Math.PI * (1 - 2 * y / 256))) * 180 / Math.PI,
  };
}
