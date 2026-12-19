import { Component, ViewEncapsulation } from '@angular/core';
import { bootstrapApplication } from '@angular/platform-browser';
import { WasteDashboard } from './waste-dashboard';
import { WasteStaff } from './waste-staff';

@Component({
  selector: 'coastguard-app',
  imports: [WasteDashboard, WasteStaff],
  template: '@if (staff) { <coastguard-staff/> } @else { <tatweer-waste/> }',
  styleUrl: './waste-dashboard.css',
  encapsulation: ViewEncapsulation.None,
})
class WasteApp {
  readonly staff = location.pathname === '/staff' || location.pathname === '/staff/';
}

bootstrapApplication(WasteApp).catch(console.error);
