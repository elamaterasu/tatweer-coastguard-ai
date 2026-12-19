import { Component, computed, DestroyRef, ElementRef, inject, input, output, signal, viewChild, afterNextRender } from '@angular/core';
import { Bounds, Position, project, unproject } from './map-projection';

type Marker = Position & { id: string; description: string };
type Drag = { pointer: number; x: number; y: number; lon: number; lat: number; moved: boolean };

@Component({
  selector: 'tatweer-waste-map',
  templateUrl: './waste-map.html',
  styleUrl: './waste-map.css',
})
export class WasteMap {
  readonly region = input.required<Bounds>();
  readonly markers = input.required<Marker[]>();
  readonly selected = input<string | null>(null);
  readonly pin = input<Position | null>(null);
  readonly placing = input(false);
  readonly pick = output<Position>();
  readonly open = output<string>();
  readonly viewport = viewChild.required<ElementRef<HTMLDivElement>>('viewport');
  readonly size = signal({ width: 0, height: 0 });
  readonly center = signal<Position | null>(null);
  readonly zoom = signal(0);
  readonly tileFailures = signal<ReadonlySet<string>>(new Set());

  readonly frame = computed(() => {
    const [west, south, east, north] = this.region();
    const [left, top] = project({ latitude: north, longitude: west });
    const [right, bottom] = project({ latitude: south, longitude: east });
    const { width, height } = this.size();
    const [x, y] = this.center() ? project(this.center()!) : [(left + right) / 2, (top + bottom) / 2];
    const scale = Math.max(1, Math.min((width - 48) / (right - left), (height - 48) / (bottom - top))) * 2 ** this.zoom();
    return { x, y, width, height, scale };
  });

  readonly tiles = computed(() => {
    const { x, y, width, height, scale } = this.frame();
    if (!width || !height) return [];
    const z = Math.max(0, Math.min(19, Math.floor(Math.log2(scale))));
    const count = 2 ** z;
    const step = 256 / count;
    const left = x - width / (2 * scale);
    const top = y - height / (2 * scale);
    const tiles = [];
    for (let row = Math.max(0, Math.floor(top / step)); row < Math.min(count, Math.ceil((top + height / scale) / step)); row++) {
      for (let col = Math.max(0, Math.floor(left / step)); col < Math.min(count, Math.ceil((left + width / scale) / step)); col++) {
        const key = `${z}/${col}/${row}`;
        tiles.push({ key, left: (col * step - left) * scale, top: (row * step - top) * scale, size: step * scale });
      }
    }
    return tiles;
  });
  readonly mapUnavailable = computed(() => {
    const tiles = this.tiles();
    return tiles.length > 0 && tiles.every(tile => this.tileFailures().has(tile.key));
  });
  readonly grid = computed(() => {
    const { x, y, width, height, scale } = this.frame();
    const westNorth = unproject(x - width / (2 * scale), y - height / (2 * scale));
    const eastSouth = unproject(x + width / (2 * scale), y + height / (2 * scale));
    const target = 120 * 360 / (scale * 256);
    const magnitude = 10 ** Math.floor(Math.log10(target));
    const step = ([1, 2, 5, 10].find(size => size * magnitude >= target) ?? 10) * magnitude;
    const precision = Math.max(0, -Math.floor(Math.log10(step)));
    const meridians = [], parallels = [];
    for (let index = Math.ceil(westNorth.longitude / step); index * step < eastSouth.longitude; index++) {
      const longitude = index * step;
      if (Math.abs(longitude) <= 180) {
        meridians.push({ value: longitude.toFixed(precision), at: this.pixel({ latitude: 0, longitude }).left });
      }
    }
    for (let index = Math.ceil(eastSouth.latitude / step); index * step < westNorth.latitude; index++) {
      const latitude = index * step;
      if (Math.abs(latitude) <= 85) {
        parallels.push({ value: latitude.toFixed(precision), at: this.pixel({ latitude, longitude: 0 }).top });
      }
    }
    return { meridians, parallels };
  });

  readonly plotted = computed(() => this.markers().map(marker => ({ ...marker, ...this.pixel(marker) }))
    .filter(({ left, top }) => left >= 0 && left <= this.frame().width && top >= 0 && top <= this.frame().height));
  readonly draft = computed(() => this.pin() ? this.pixel(this.pin()!) : null);

  private drag: Drag | null = null;

  constructor() {
    const destroy = inject(DestroyRef);
    afterNextRender(() => {
      const observer = new ResizeObserver(([entry]) => {
        this.size.set({ width: entry.contentRect.width, height: entry.contentRect.height });
      });
      observer.observe(this.viewport().nativeElement);
      destroy.onDestroy(() => observer.disconnect());
    });
  }

  tileFailed(key: string): void {
    this.tileFailures.update(failures => new Set([...Array.from(failures).slice(-200), key]));
  }

  tileLoaded(key: string): void {
    if (!this.tileFailures().has(key)) return;
    this.tileFailures.update(failures => {
      const next = new Set(failures);
      next.delete(key);
      return next;
    });
  }

  reset(): void {
    this.center.set(null);
    this.zoom.set(0);
  }

  focus(position: Position): void {
    this.center.set(position);
  }

  changeZoom(step: number): void {
    this.zoom.update(zoom => Math.max(-2, Math.min(8, zoom + step)));
  }

  placeAtCenter(): void {
    const { x, y } = this.frame();
    this.pick.emit(unproject(x, y));
  }

  private pixel(position: Position): { left: number; top: number } {
    const [px, py] = project(position);
    const { x, y, width, height, scale } = this.frame();
    return { left: width / 2 + (px - x) * scale, top: height / 2 + (py - y) * scale };
  }

  start(event: PointerEvent): void {
    if (!event.isPrimary || event.button !== 0 || (event.target as Element).closest('button, a')) return;
    const { x, y } = this.frame();
    this.drag = { pointer: event.pointerId, x: event.clientX, y: event.clientY, lon: x, lat: y, moved: false };
    this.viewport().nativeElement.setPointerCapture(event.pointerId);
  }

  move(event: PointerEvent): void {
    const drag = this.drag;
    if (!drag || drag.pointer !== event.pointerId) return;
    const dx = event.clientX - drag.x, dy = event.clientY - drag.y;
    if (!drag.moved && Math.hypot(dx, dy) < 6) return;
    drag.moved = true;
    const { scale } = this.frame();
    this.moveCenter(drag.lon - dx / scale, drag.lat - dy / scale);
  }

  end(event: PointerEvent): void {
    const drag = this.drag;
    if (!drag || drag.pointer !== event.pointerId) return;
    this.drag = null;
    if (drag.moved || !this.placing()) return;
    const bounds = this.viewport().nativeElement.getBoundingClientRect();
    const { x, y, width, height, scale } = this.frame();
    this.pick.emit(unproject(x + (event.clientX - bounds.left - width / 2) / scale,
      y + (event.clientY - bounds.top - height / 2) / scale));
  }

  cancel(): void {
    this.drag = null;
  }

  key(event: KeyboardEvent): void {
    if (event.target !== this.viewport().nativeElement) return;
    const { x, y, scale } = this.frame();
    const moves: Record<string, [number, number]> = {
      ArrowLeft: [-70, 0], ArrowRight: [70, 0], ArrowUp: [0, -70], ArrowDown: [0, 70],
    };
    if (event.key in moves) {
      const [dx, dy] = moves[event.key];
      this.moveCenter(x + dx / scale, y + dy / scale);
    } else if (event.key === '+' || event.key === '=') {
      this.changeZoom(1);
    } else if (event.key === '-') {
      this.changeZoom(-1);
    } else {
      return;
    }
    event.preventDefault();
  }

  private moveCenter(x: number, y: number): void {
    this.center.set(unproject(Math.max(0, Math.min(256, x)), Math.max(0, Math.min(256, y))));
  }
}
