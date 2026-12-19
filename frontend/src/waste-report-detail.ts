import { DatePipe, DecimalPipe } from '@angular/common';
import { Component, computed, input, output, signal } from '@angular/core';
import { acceptsPhoto, API, encodePhoto, ReportDetail, requestKey, serviceError, wasteJson } from './waste-api';

const REVIEW_ACTIONS = [
  { value: 'verify', label: 'Verify report' },
  { value: 'dismiss', label: 'Dismiss report' },
  { value: 'duplicate', label: 'Link duplicate' },
  { value: 'restore', label: 'Restore report' },
  { value: 'plan', label: 'Plan cleanup' },
  { value: 'clean', label: 'Mark cleaned up' },
  { value: 'reopen', label: 'Reopen report' },
  { value: 'category', label: 'Set corrected category' },
  { value: 'undo', label: 'Undo last review decision' },
] as const;

@Component({
  selector: 'tatweer-waste-detail',
  imports: [DatePipe, DecimalPipe],
  templateUrl: './waste-report-detail.html',
})
export class WasteReportDetail {
  readonly report = input.required<ReportDetail>();
  readonly token = input('');
  readonly changed = output<ReportDetail>();
  readonly related = output<string>();
  readonly mode = signal<'visible' | 'removed' | 'review' | null>(null);
  readonly kind = signal('');
  readonly note = signal('');
  readonly target = signal('');
  readonly category = signal('');
  readonly selectedPhoto = signal<File | null>(null);
  readonly photoIndex = signal(0);
  readonly activePhoto = computed(() => this.report().photoUrls[this.photoIndex()]);
  readonly busy = signal(false);
  readonly message = signal('');
  readonly error = signal('');
  readonly photoError = signal('');
  readonly actions = REVIEW_ACTIONS;
  private key = requestKey();

  start(mode: 'visible' | 'removed' | 'review'): void {
    if (mode === 'removed' && (this.report().cleanupReportedByVisitor || this.report().cleanupStatus === 'Cleaned up')) return;
    this.mode.set(mode);
    this.kind.set('');
    this.note.set('');
    this.target.set('');
    this.category.set(this.report().category ?? '');
    this.selectedPhoto.set(null);
    this.photoError.set('');
    this.message.set('');
    this.edited();
  }

  approveCleanup(): void {
    this.start('review');
    this.kind.set('clean');
  }

  updateKind(kind: string): void {
    this.kind.set(kind);
    this.selectedPhoto.set(null);
    this.photoError.set('');
    this.edited();
  }

  choose(file: File | undefined): void {
    this.photoError.set(file && !acceptsPhoto(file) ? 'Choose JPEG, PNG or WebP up to 10 MB.' : '');
    this.selectedPhoto.set(file && acceptsPhoto(file) ? file : null);
    this.edited();
  }

  edited(): void {
    this.key = requestKey();
    this.error.set('');
  }

  async submit(event: Event): Promise<void> {
    event.preventDefault();
    const mode = this.mode();
    if (this.busy() || !mode || this.photoError()) return;
    if (mode === 'review' && !this.token()) {
      this.error.set('Open the reviewer queue to save decisions.');
      return;
    }
    const kind = mode === 'review' ? this.kind() : mode;
    if (!kind) {
      this.error.set('Choose a reviewer action.');
      return;
    }
    this.busy.set(true);
    this.error.set('');
    try {
      const file = this.selectedPhoto();
      const photo = file ? await encodePhoto(file) : undefined;
      const updated = await wasteJson<ReportDetail>(
        API + '/' + this.report().id + (mode === 'review' ? '/review' : '/observations'),
        this.token(),
        { kind, note: this.note(), target: this.target().trim(), category: this.category(), requestKey: this.key, photo },
      );
      this.changed.emit(updated);
      this.mode.set(null);
      this.key = requestKey();
      this.message.set(mode === 'review' ? 'Review decision saved.' : mode === 'visible' ? 'Observation saved.' : '');
    } catch (error) {
      this.error.set(serviceError(error, 'The connection was interrupted. Retry to recover the same observation or decision.'));
    } finally {
      this.busy.set(false);
    }
  }

  async withdraw(): Promise<void> {
    if (this.busy()) return;
    this.busy.set(true);
    this.error.set('');
    try {
      this.changed.emit(await wasteJson<ReportDetail>(API + '/' + this.report().id + '/withdraw-consent', this.token(), {}));
      this.message.set('Photo reuse permission withdrawn.');
    } catch (error) {
      this.error.set(serviceError(error, 'Permission could not be withdrawn. Try again.'));
    } finally {
      this.busy.set(false);
    }
  }
}
