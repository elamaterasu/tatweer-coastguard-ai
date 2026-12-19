import { Component, computed, ElementRef, signal, viewChild } from '@angular/core';
import { DatePipe, DecimalPipe } from '@angular/common';
import { Bounds, Position } from './map-projection';
import { WasteMap } from './waste-map';
import { WasteReportDetail } from './waste-report-detail';
import {
  acceptsPhoto, API, encodePhoto, MAX_PHOTOS, MAX_TOTAL_PHOTO_BYTES,
  Report, ReportDetail, requestKey, serviceError, wasteJson,
} from './waste-api';

type View = 'active' | 'resolved';
type DraftPhoto = { file: File; preview: string };
function belongsIn(report: Report, view: View): boolean {
  if (view === 'resolved') return report.cleanupStatus === 'Cleaned up';
  return report.cleanupStatus !== 'Cleaned up' && !['Dismissed', 'Duplicate'].includes(report.evidenceStatus);
}

@Component({
  selector: 'tatweer-waste',
  imports: [DatePipe, DecimalPipe, WasteMap, WasteReportDetail],
  templateUrl: './waste-dashboard.html',
})
export class WasteDashboard {
  readonly reports = signal<Report[]>([]);
  readonly view = signal<View>('active');
  readonly visibleReports = computed(() => this.reports().filter(report =>
    belongsIn(report, this.view()),
  ));
  readonly region = signal<Bounds | null>(null);
  readonly selected = signal<Report | null>(null);
  readonly detail = signal<ReportDetail | null>(null);
  readonly detailError = signal('');
  readonly pin = signal<Position | null>(null);
  readonly filing = signal(false);
  readonly placing = signal(false);
  readonly loading = signal(true);
  readonly sending = signal(false);
  readonly locating = signal(false);
  readonly listError = signal('');
  readonly regionError = signal('');
  readonly photoError = signal('');
  readonly submitError = signal('');
  readonly locationMessage = signal('');
  readonly submitted = signal('');
  readonly description = signal('');
  readonly files = signal<DraftPhoto[]>([]);
  readonly modelConsent = signal(false);
  readonly map = viewChild(WasteMap);
  readonly mapSection = viewChild.required<ElementRef<HTMLElement>>('mapSection');
  readonly panel = viewChild.required<ElementRef<HTMLElement>>('panel');

  private key = requestKey();
  private locationAttempt = 0;
  private reportsRequest = 0;
  private detailRequest = 0;
  private readonly visitorReady = wasteJson('/api/waste/visitor').then(() => true, () => false);

  constructor() {
    void this.load();
    void this.loadRegion();
    const shared = new URLSearchParams(location.search).get('report');
    if (shared && /^[a-f0-9]{32}$/.test(shared)) void this.openShared(shared);
  }

  async loadRegion(): Promise<void> {
    this.regionError.set('');
    try {
      this.region.set(await wasteJson<Bounds>('/api/waste/region'));
    } catch {
      this.regionError.set('The map region could not load.');
    }
  }

  async load(refreshDetail = false): Promise<void> {
    const request = ++this.reportsRequest;
    this.loading.set(true);
    this.listError.set('');
    try {
      const reports = await wasteJson<Report[]>(API);
      if (request === this.reportsRequest) {
        this.reports.set(reports);
        const selected = this.selected();
        if (refreshDetail && selected) {
          const current = reports.find(report => report.id === selected.id);
          if (current && belongsIn(selected, this.view()) && !belongsIn(current, this.view())) {
            this.closeDetails();
          } else {
            this.selected.set(current ?? selected);
            void this.loadDetail(selected.id);
          }
        }
      }
    } catch {
      if (request === this.reportsRequest) this.listError.set('Reports could not load. Try again.');
    } finally {
      if (request === this.reportsRequest) this.loading.set(false);
    }
  }

  startReport(): void {
    this.filing.set(true);
    this.closeDetails();
    this.showPanel();
  }

  cancelReport(): void {
    this.locationAttempt++;
    this.locating.set(false);
    this.filing.set(false);
    this.placing.set(false);
  }

  setDescription(value: string): void {
    this.description.set(value);
    this.edited();
  }

  choose(input: HTMLInputElement): void {
    const incoming = Array.from(input.files ?? []);
    input.value = '';
    if (!incoming.length) return;
    this.photoError.set('');
    if (incoming.some(file => !acceptsPhoto(file))) {
      this.photoError.set('Choose a non-empty JPEG, PNG or WebP photo up to 10 MB.');
      return;
    }
    const current = this.files();
    const total = [...current.map(photo => photo.file), ...incoming].reduce((size, file) => size + file.size, 0);
    if (current.length + incoming.length > MAX_PHOTOS || total > MAX_TOTAL_PHOTO_BYTES) {
      this.photoError.set('Choose up to four photos totaling 20 MB or less.');
      return;
    }
    this.files.set([...current, ...incoming.map(file => ({ file, preview: URL.createObjectURL(file) }))]);
    this.edited();
  }

  removePhoto(photo: DraftPhoto): void {
    URL.revokeObjectURL(photo.preview);
    this.files.update(files => files.filter(item => item !== photo));
    this.photoError.set('');
    this.edited();
  }

  setConsent(value: boolean): void {
    this.modelConsent.set(value);
    this.edited();
  }

  chooseOnMap(): void {
    this.placing.set(true);
    this.locationMessage.set('Tap the map to place or move your pin.');
    this.mapSection().nativeElement.scrollIntoView({ block: 'nearest' });
  }

  setPin(position: Position): void {
    if (this.sending()) return;
    this.locationAttempt++;
    this.locating.set(false);
    this.pin.set({
      latitude: Math.max(-85, Math.min(85, position.latitude)),
      longitude: Math.max(-180, Math.min(180, position.longitude)),
    });
    this.locationMessage.set('Pin placed. Tap another spot to adjust it.');
    this.edited();
  }

  useLocation(): void {
    if (!navigator.geolocation || !window.isSecureContext) {
      this.chooseOnMap();
      this.locationMessage.set('Location is unavailable on this connection. Place your pin on the map.');
      return;
    }
    const attempt = ++this.locationAttempt;
    this.locating.set(true);
    this.locationMessage.set('Waiting for your location…');
    navigator.geolocation.getCurrentPosition(({ coords }) => {
      if (attempt !== this.locationAttempt) return;
      this.placing.set(true);
      this.setPin(coords);
      this.map()?.focus(this.pin()!);
      this.mapSection().nativeElement.scrollIntoView({ block: 'nearest' });
    }, error => {
      if (attempt !== this.locationAttempt) return;
      this.locating.set(false);
      this.chooseOnMap();
      this.locationMessage.set(error.code === 1
        ? 'Location permission was denied. Place your pin on the map.'
        : 'Your location could not be found. Place your pin on the map.');
    }, { timeout: 9000 });
  }

  open(id: string): void {
    if (this.sending()) return;
    const report = this.reports().find(item => item.id === id);
    if (!report) return;
    this.cancelReport();
    this.closeDetails();
    this.selected.set(report);
    void this.loadDetail(id);
    this.map()?.focus(report);
    this.showPanel();
  }

  closeDetails(): void {
    this.detailRequest++;
    this.selected.set(null);
    this.detail.set(null);
    this.detailError.set('');
    this.submitted.set('');
  }

  setView(mode: View): void {
    this.view.set(mode);
    const selected = this.selected();
    if (selected && !belongsIn(selected, mode)) this.closeDetails();
  }

  async loadDetail(id: string): Promise<void> {
    const request = ++this.detailRequest;
    this.detailError.set('');
    try {
      await this.visitorReady;
      const detail = await wasteJson<ReportDetail>(API + '/' + id);
      if (request === this.detailRequest) this.detail.set(detail);
    } catch (error) {
      if (request === this.detailRequest) this.detailError.set(serviceError(error, 'Report details could not load.'));
    }
  }

  async openShared(id: string): Promise<void> {
    this.closeDetails();
    const pending = this.loadDetail(id);
    const request = this.detailRequest;
    await pending;
    if (request !== this.detailRequest) return;
    const report = this.detail();
    if (report) {
      this.cancelReport();
      this.setView(report.cleanupStatus === 'Cleaned up' ? 'resolved' : 'active');
      this.selected.set(report);
      this.map()?.focus(report);
      this.showPanel();
    }
  }

  updated(report: ReportDetail): void {
    if (this.selected()?.id === report.id) {
      this.detailRequest++;
      this.selected.set(report);
      this.detail.set(report);
    }
    this.reports.update(items => items.map(item => item.id === report.id ? report : item));
    void this.load();
  }

  async submit(event: Event): Promise<void> {
    event.preventDefault();
    if (this.sending()) return;
    this.submitError.set('');
    const files = this.files(), pin = this.pin(), description = this.description().trim();
    if (!files.length || !pin || !description) {
      this.submitError.set('Place a pin, choose a photo, and enter a short description.');
      return;
    }
    this.locationAttempt++;
    this.locating.set(false);
    this.sending.set(true);
    try {
      if (!await this.visitorReady) throw new Error('The browser session could not be started. Reload and try again.');
      const photos = await Promise.all(files.map(photo => encodePhoto(photo.file)));
      const report = await wasteJson<Report>(API, '', {
        ...pin, requestKey: this.key, description, photos, modelConsent: this.modelConsent(),
      });
      this.reports.update(items => [report, ...items.filter(item => item.id !== report.id)]);
      void this.load();
      this.setView(report.cleanupStatus === 'Cleaned up' ? 'resolved' : 'active');
      this.submitted.set(report.id);
      this.selected.set(report);
      void this.loadDetail(report.id);
      this.placing.set(false);
      this.filing.set(false);
      this.description.set('');
      files.forEach(photo => URL.revokeObjectURL(photo.preview));
      this.files.set([]);
      this.modelConsent.set(false);
      this.photoError.set('');
      this.pin.set(null);
      this.locationMessage.set('');
      this.key = requestKey();
      this.map()?.focus(report);
      this.showPanel();
    } catch (error) {
      this.submitError.set(serviceError(error, 'The connection was interrupted. Retry this report to recover the same report ID.'));
    } finally {
      this.sending.set(false);
    }
  }

  private edited(): void {
    this.key = requestKey();
    this.submitError.set('');
  }

  private showPanel(): void {
    this.panel()?.nativeElement.focus();
  }
}
