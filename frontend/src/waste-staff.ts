import { Component, computed, signal } from '@angular/core';
import { WasteReportDetail } from './waste-report-detail';
import { API, Report, ReportDetail, reviewerHeaders, serviceError, wasteJson } from './waste-api';

const REVIEW = '/api/waste/review';

@Component({
  selector: 'coastguard-staff',
  imports: [WasteReportDetail],
  templateUrl: './waste-staff.html',
})
export class WasteStaff {
  readonly token = signal('');
  readonly busy = signal(false);
  readonly error = signal('');
  readonly detailError = signal('');
  readonly selectedId = signal('');
  readonly detail = signal<ReportDetail | null>(null);
  readonly reports = signal<Report[]>([]);
  readonly filter = signal('pending');
  readonly evidence = signal('');
  readonly visibleReports = computed(() => this.reports().filter(report => {
    if (this.evidence() && report.evidenceStatus !== this.evidence()) return false;
    const filter = this.filter();
    switch (filter) {
      case 'pending': return report.cleanupPending;
      case 'active': return report.cleanupStatus !== 'Cleaned up' && !['Dismissed', 'Duplicate'].includes(report.evidenceStatus);
      case 'resolved': return report.cleanupStatus === 'Cleaned up';
      case 'archived': return ['Dismissed', 'Duplicate'].includes(report.evidenceStatus);
      default: return true;
    }
  }));
  private detailRequest = 0;

  async signIn(event: Event, field: HTMLInputElement): Promise<void> {
    event.preventDefault();
    const token = field.value;
    if (!token.trim() || this.busy()) return;
    this.busy.set(true);
    this.error.set('');
    field.value = '';
    try {
      this.reports.set(await wasteJson<Report[]>(REVIEW, token));
      this.token.set(token);
      this.filter.set('pending');
      this.evidence.set('');
    } catch (error) {
      this.error.set(serviceError(error, 'Staff sign-in failed. Try again.'));
    } finally {
      this.busy.set(false);
    }
  }

  signOut(): void {
    this.closeReport();
    this.token.set('');
    this.reports.set([]);
    this.error.set('');
  }

  async refresh(): Promise<void> {
    if (this.busy()) return;
    this.busy.set(true);
    this.error.set('');
    try {
      this.reports.set(await wasteJson<Report[]>(REVIEW, this.token()));
      const selected = this.selectedId();
      if (selected) void this.openReport(selected);
    } catch (error) {
      this.error.set(serviceError(error, 'The review queue could not load.'));
    } finally {
      this.busy.set(false);
    }
  }

  async openReport(id: string): Promise<void> {
    const request = ++this.detailRequest;
    const token = this.token();
    this.selectedId.set(id);
    this.detail.set(null);
    this.detailError.set('');
    try {
      const detail = await wasteJson<ReportDetail>(API + '/' + id, token);
      if (request === this.detailRequest) this.detail.set(detail);
    } catch (error) {
      if (request === this.detailRequest) this.detailError.set(serviceError(error, 'The report could not load.'));
    }
  }

  closeReport(): void {
    this.detailRequest++;
    this.selectedId.set('');
    this.detail.set(null);
    this.detailError.set('');
  }

  updated(report: ReportDetail): void {
    if (this.selectedId() === report.id) this.detail.set(report);
    this.reports.update(reports => reports.map(item => item.id === report.id ? report : item));
  }

  async exportEligible(): Promise<void> {
    this.busy.set(true);
    this.error.set('');
    try {
      const response = await fetch(REVIEW + '/export', {
        headers: reviewerHeaders(this.token()), signal: AbortSignal.timeout(45000),
      });
      if (!response.ok) throw new Error('The eligible photo export could not be downloaded.');
      const url = URL.createObjectURL(await response.blob());
      const anchor = document.createElement('a');
      anchor.href = url;
      anchor.download = 'eligible-waste-photos.zip';
      anchor.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (error) {
      this.error.set(serviceError(error, 'The eligible photo export could not be downloaded.'));
    } finally {
      this.busy.set(false);
    }
  }
}
