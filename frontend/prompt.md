# GitHub Copilot Master Prompt: Face Recognition Attendance System Frontend

Act as a senior frontend engineer and UI/UX designer specializing in modern React applications, enterprise dashboards, and real-time web applications.

Your task is to design and implement a complete, production-quality frontend for my **Face Recognition Attendance Management System**.

The project requirements and architecture are documented in the root `README.md`. Read and understand the README completely before implementing anything.

Do not build a generic dashboard. Build a functional, professional attendance management application that integrates with my existing FastAPI backend.

---

# 1. Project overview

The application is a web-based attendance management system for organizations with hundreds of employees.

The backend uses:
- FastAPI (Python 3.12+)
- PostgreSQL
- SQLAlchemy 2.0
- Alembic
- OpenCV YuNet face detection
- OpenCV SFace face recognition
- JWT/session-based authentication

The frontend must use:
- React
- Vite
- TypeScript

The frontend should support:
- HR and administrator management.
- Employee management.
- Face enrollment and approval.
- Camera-based attendance check-in/check-out.
- Attendance reports.
- Shift and holiday management.
- Leave requests and approvals.
- Attendance correction requests.
- Device monitoring.
- Notifications.
- Audit logs.
- System settings.

The application should be intuitive, smooth, responsive, accessible, and visually consistent.

# 2. First inspect the existing repository

Before creating or modifying files:

1. Inspect the complete frontend directory.
2. Read the root `README.md`.
3. Inspect the existing backend routers, Pydantic schemas, authentication dependencies, and API response structures.
4. Inspect the backend API documentation at `/docs` if the backend is running.
5. Identify existing API endpoints and their actual request/response formats.
6. Identify the authentication mechanism and how permissions are represented.
7. Check whether frontend dependencies and configurations already exist.

Important rules:

- Do not assume endpoints exist simply because they are mentioned in the README.
- Do not invent API response fields.
- Do not modify backend code unless explicitly requested.
- Do not overwrite existing working frontend code without understanding it.
- Reuse existing components, utilities, and dependencies where appropriate.
- If a backend endpoint is not implemented, create a clearly documented API integration placeholder rather than pretending it works.
- Keep the implementation compatible with the actual backend.

Create a short implementation plan before coding.

# 3. Frontend technology stack

Use the following stack:

**Core**
- React
- Vite
- TypeScript
- React Router DOM

**API and state management**
- Axios
- TanStack React Query
- Zustand

**Forms and validation**
- React Hook Form
- Zod
- @hookform/resolvers

**UI and styling**
- Tailwind CSS
- shadcn/ui components
- Lucide React icons
- Responsive CSS layouts

**Data visualization**
- Recharts

**Date and time**
- date-fns

Use consistent dependencies and avoid unnecessary libraries.

If an equivalent dependency already exists in the project, prefer reusing it instead of installing another one.

# 4. UI/UX design direction

Create a modern enterprise SaaS dashboard.

The interface should feel professional, clean, lightweight, and easy to navigate.

Design characteristics:

- Modern sidebar navigation.
- Clean top navigation bar.
- Consistent spacing and typography.
- Rounded cards with subtle borders.
- Soft shadows used sparingly.
- Clear visual hierarchy.
- Attractive tables with sorting and pagination.
- Professional charts and statistics.
- Smooth transitions and hover effects.
- Responsive layouts for desktop, tablet, and mobile.
- Light and dark theme support.
- Loading skeletons.
- Empty states.
- Error states.
- Confirmation dialogs for destructive operations.
- Toast notifications for successful and failed operations.

Avoid:
- Excessive gradients.
- Excessive animations.
- Overcrowded dashboards.
- Too many colors.
- Unnecessary decorative elements.
- Inconsistent button and form designs.

Use a consistent color system:
- Primary: professional blue or indigo.
- Success: green.
- Warning: amber.
- Danger: red.
- Neutral: slate/gray.

Use color consistently to communicate application status.

# 5. Application layout

Create a reusable application layout consisting of:

## Sidebar

Include navigation items:

- Dashboard
- Employees
- Face Enrollment
- Attendance
- Kiosk
- Shifts
- Holidays
- Leave Management
- Corrections
- Reports
- Devices
- Notifications
- Audit Logs
- Settings

Display only the navigation items permitted by the authenticated user's roles and permissions.

The sidebar should:
- Support collapsed and expanded modes.
- Show active navigation states.
- Use Lucide icons.
- Work on mobile with a slide-out drawer.
- Preserve navigation usability on smaller screens.

## Top navigation

Include:
- Page title or breadcrumb.
- Global search where appropriate.
- Notification indicator.
- Theme switcher.
- User profile menu.
- Logout action.

## Main content

Use a consistent content container with responsive spacing.

Every page should have:
- A clear page heading.
- A short description where useful.
- Primary actions.
- Filters where appropriate.
- Loading, error, and empty states.

# 6. Authentication

Implement:

## Login page

Design a modern login page with:
- Application logo/name.
- Username input.
- Password input with visibility toggle.
- Remember-me option only if supported by the backend session design.
- Login button with loading state.
- Validation messages.
- Error messages for invalid credentials and inactive accounts.

## Authentication architecture

Implement:
- Authentication API service.
- Zustand authentication store.
- Protected routes.
- Role/permission-based route guards.
- Current-user loading.
- Logout.
- Session expiration handling.
- Unauthorized API response handling.

Use the actual authentication contract from the backend.

Never store passwords.

Follow the backend's session/token security design. If tokens are returned to the browser, follow the backend's documented storage and refresh strategy. Do not assume a refresh-token endpoint exists.

Do not expose secrets in frontend environment variables.

# 7. Dashboard

Create a role-aware dashboard.

For HR and administrators, display:

- Total active employees.
- Present today.
- Late arrivals.
- Absent employees.
- Employees currently checked in.
- Employees on leave.
- Attendance completion percentage.

Include:
- Attendance overview chart.
- Weekly attendance trends.
- Department attendance summary.
- Recent attendance activity.
- Recent notifications.
- Quick action buttons.

For managers:
- Department attendance summary.
- Department employee statistics.
- Late and absent employees.
- Pending leave and correction requests.

For employees:
- Personal attendance summary.
- Today's check-in/check-out information.
- Monthly attendance history.
- Leave request status.
- Pending correction requests.

Do not display statistics the backend does not provide. Use available report endpoints or implement clearly separated integration placeholders.

# 8. Employee management

Create an employee management module.

## Employee list

Features:
- Search employees.
- Filter by department.
- Filter by active/inactive status.
- Pagination.
- Sorting.
- View employee details.
- Add employee.
- Edit employee.
- Deactivate employee.

Display:
- Employee code.
- Full name.
- Department.
- Position.
- Email.
- Phone.
- Employment status.

## Employee form

Create reusable forms with:
- Employee code.
- First name.
- Last name.
- Email.
- Phone.
- Department.
- Position.
- Active status where permitted.

Use React Hook Form and Zod.

Follow actual backend fields and validation requirements.

## Employee details

Display:
- Employee information.
- Department and position.
- Attendance history.
- Shift assignment.
- Leave history.
- Face enrollment status.

Do not expose raw biometric embeddings or sensitive face-template data.

# 9. Face enrollment

Create a guided face enrollment interface for HR.

The enrollment workflow should support:

1. Select an employee.
2. Display enrollment instructions.
3. Request camera permission.
4. Show a live camera preview.
5. Guide the employee through different face positions.
6. Capture multiple frames.
7. Display capture progress.
8. Show quality feedback if provided by the backend.
9. Allow rejected captures to be repeated.
10. Submit the enrollment session.
11. Display enrollment status.
12. Show pending approval or approved status.

Follow the README enrollment rules:
- Minimum 3 templates.
- Recommended target of 5.
- Maximum 10 active templates.
- New templates remain inactive until approval.

Important:
- Do not perform face recognition in the browser.
- Do not calculate or store face embeddings in the frontend.
- Send captured image frames to the backend enrollment API.
- Do not automatically approve enrollment unless the backend explicitly supports it.
- Provide clear consent information before capturing biometric data.
- Provide an accessible alternative when camera enrollment is unavailable.

# 10. Attendance kiosk

Create a dedicated full-screen kiosk interface.

This interface is used at an organization's entrance.

Design:
- Large application logo.
- Current date and time.
- Large camera preview.
- Camera permission handling.
- Clear employee instructions.
- Capture/scan interaction.
- Processing indicator.
- Recognition result.
- Check-in/check-out confirmation.
- Error and retry states.

Show useful states such as:
- Ready to scan.
- Camera unavailable.
- Processing.
- Attendance recorded.
- Unknown face.
- Low-quality image.
- Duplicate scan.
- Cooldown active.
- Network unavailable.

Follow backend recognition rules:
- Backend performs YuNet face detection and SFace matching.
- Backend performs quality checks.
- Backend applies matching threshold and margin.
- Backend applies cooldown and duplicate rules.
- Backend writes scan logs and attendance events.

Do not claim that a person has been identified until the backend confirms it.

YuNet and SFace alone cannot detect photo/video attacks. Do not present the camera UI as providing liveness verification unless the backend confirms that liveness checking is enabled.

## Offline-tolerant kiosk

Implement an offline state indicator and connection monitoring.

Only queue attendance requests if the backend provides a safe, idempotent offline synchronization contract. Do not automatically replay camera images or unverified attendance punches.

Never fabricate a successful attendance result while offline.

# 11. Attendance management

Create an attendance module with:

## Attendance overview

Display:
- Total employees.
- Present.
- Late.
- Absent.
- Incomplete.
- Half day.
- On leave.
- Holiday.
- Day off.

## Attendance table

Include:
- Employee.
- Employee code.
- Department.
- Work date.
- Check-in.
- Check-out.
- Worked duration.
- Attendance status.

Features:
- Search.
- Date filters.
- Department filters.
- Status filters.
- Pagination.
- Sorting.
- Export if supported by the backend.

## Attendance calendar

Create a monthly calendar view showing attendance status for each day.

Use consistent status colors and accessible labels.

## Attendance corrections

Allow employees to:
- Submit correction requests.
- Explain the reason.
- View request status.
- View decision comments.

Allow authorized HR/managers to:
- Review pending requests.
- Approve or reject requests.
- Add decision comments.
- View correction history.

Display the audit history where supported.

# 12. Shifts and holidays

Create:

## Shift management

- Shift list.
- Create shift.
- Edit shift.
- Start time.
- End time.
- Grace period.
- Working days.
- Active status.

## Shift assignment

- Select employee.
- Select shift.
- Select effective date.
- Select end date if applicable.
- Display assignment history.

Support night shifts correctly in the UI.

## Holidays

- Holiday list.
- Add holiday.
- Edit holiday.
- Delete holiday where permitted.
- Calendar display.

# 13. Leave management

Create:

## Employee leave interface

- Submit leave request.
- Select leave type.
- Start date.
- End date.
- Reason.
- View leave balance if supported.
- View request history.

## HR/manager interface

- Pending requests.
- Employee information.
- Leave dates.
- Leave type.
- Reason.
- Approve or reject.
- Decision comments.
- Request history.

Clearly distinguish pending, approved, rejected, and cancelled requests.

# 14. Reports and analytics

Create a reporting dashboard with:
- Daily attendance.
- Weekly attendance.
- Monthly attendance.
- Department attendance.
- Late arrival reports.
- Absence reports.
- Leave reports.
- Employee attendance history.

Use Recharts for:
- Bar charts.
- Line charts.
- Pie/donut charts.

Provide:
- Date range filters.
- Department filters.
- Export to CSV where supported.
- Print-friendly reports.

Charts must use real backend data. Do not create fake statistics in production components.

# 15. Device monitoring

Create a device management page.

Display:
- Device name.
- Device identifier.
- Location.
- Device status.
- Last heartbeat.
- Last activity.
- Connection status.

Use clear indicators:
- Online.
- Offline.
- Inactive.

Do not expose device API keys or secret credentials.

# 16. Notifications and audit logs

## Notifications

Create:
- Notification list.
- Unread indicator.
- Mark as read.
- Notification details.
- Empty state.

## Audit logs

For authorized administrators, display:
- Actor.
- Action.
- Resource.
- Timestamp.
- Relevant metadata where permitted.

Add filters for:
- User.
- Action.
- Resource.
- Date range.

Do not expose passwords, tokens, or raw biometric information in logs.

# 17. Settings

Create settings pages for authorized administrators.

Include the settings supported by the backend:

- Application settings.
- Organization timezone.
- Face recognition threshold.
- Face matching margin.
- Liveness configuration.
- Face quality settings.
- Enrollment settings.
- Scan cooldown.
- Retention settings.

Display descriptions and validation ranges.

The face recognition thresholds are stored in the backend `system_settings` table. Read and update them through the appropriate API instead of hardcoding them in the frontend.

Do not change security-sensitive settings without a confirmation step.

# 18. API architecture

Organize API communication in a dedicated directory.

Suggested structure:

frontend/src/
  api/
    client.ts
    auth.ts
    employees.ts
    enrollment.ts
    attendance.ts
    shifts.ts
    holidays.ts
    leave.ts
    corrections.ts
    reports.ts
    devices.ts
    notifications.ts
    settings.ts
    audit.ts

Requirements:

- Centralized Axios instance.
- Configurable API base URL.
- Consistent error handling.
- Authentication headers according to backend requirements.
- Request cancellation where appropriate.
- TanStack Query for server-state management.
- Query invalidation after successful mutations.
- Typed API responses.
- Loading and error handling.

Use:

`VITE_API_BASE_URL`

Do not hardcode the backend URL throughout components.

The README currently describes an API base URL using `/api/v1`, but existing backend routes may use different prefixes. Inspect the actual router registration and use the real API paths.

# 19. Suggested frontend structure

Use a feature-based architecture:

frontend/
  src/
    main.tsx
    App.tsx

    api/
      client.ts
      auth.ts
      employees.ts
      enrollment.ts
      attendance.ts
      leave.ts
      shifts.ts
      reports.ts

    routes/
      index.tsx
      ProtectedRoute.tsx
      PermissionRoute.tsx

    store/
      authStore.ts
      uiStore.ts

    features/
      auth/
      dashboard/
      employees/
      enrollment/
      kiosk/
      attendance/
      leave/
      corrections/
      shifts/
      reports/
      devices/
      notifications/
      settings/
      audit/

    components/
      layout/
      ui/
      forms/
      tables/
      charts/
      camera/

    hooks/
      useCamera.ts
      usePermission.ts
      useDebounce.ts

    types/
      auth.ts
      employee.ts
      attendance.ts
      leave.ts
      shift.ts

    utils/
      date.ts
      format.ts
      constants.ts

    styles/

You may improve this structure if the existing project requires it.

# 20. Performance and user experience

Prioritize a smooth experience.

Implement:
- Lazy loading for feature pages.
- Reusable components.
- React Query caching.
- Debounced search.
- Pagination.
- Skeleton loading.
- Optimistic updates only when safe.
- Proper cleanup of camera streams.
- Cleanup of event listeners and subscriptions.
- Responsive layouts.
- Accessible forms and navigation.
- Error boundaries.

Avoid unnecessary re-renders and oversized components.

Keep components small and focused.

# 21. Security requirements

- Protect all authenticated routes.
- Enforce permissions in the frontend for usability, but remember that backend authorization is authoritative.
- Never store passwords.
- Never expose API secrets.
- Never expose face embeddings.
- Never treat a frontend recognition result as authoritative.
- Never bypass backend permission checks.
- Handle session expiration safely.
- Avoid logging sensitive information.
- Request camera access only when the user enters an appropriate camera workflow.
- Stop camera tracks when leaving camera pages.
- Use HTTPS in production.

# 22. Testing

Add frontend tests for important workflows.

At minimum, test:
- Login.
- Logout.
- Protected routes.
- Permission-based navigation.
- Employee form validation.
- Employee listing.
- Attendance filters.
- API error handling.
- Camera permission failure.
- Enrollment workflow states.

Use the test framework already configured in the project. If none exists, choose a suitable React testing setup.

Ensure the frontend builds successfully.

# 23. Implementation phases

Implement the frontend incrementally.

**Phase 1: Foundation**
- Project configuration.
- Dependencies.
- Tailwind and UI components.
- Routing.
- API client.
- Authentication store.
- Application layout.

**Phase 2: Core management**
- Dashboard.
- Employee management.
- Employee details.
- User profile.

**Phase 3: Attendance**
- Kiosk.
- Camera integration.
- Face enrollment.
- Attendance records.
- Attendance calendar.

**Phase 4: Organization management**
- Shifts.
- Holidays.
- Leave requests.
- Corrections.

**Phase 5: Administration**
- Reports.
- Devices.
- Notifications.
- Settings.
- Audit logs.

**Phase 6: Quality**
- Responsive design.
- Accessibility.
- Testing.
- Error handling.
- Performance optimization.
- Production build.

After each phase:
1. Check TypeScript errors.
2. Run linting.
3. Run relevant tests.
4. Verify API integration.
5. Fix problems before moving to the next phase.

# 24. Final requirements

The finished application must:

- Look like a professional enterprise attendance management platform.
- Have a consistent and attractive interface.
- Work on desktop, tablet, and mobile.
- Use real backend API data.
- Respect authentication and role-based permissions.
- Have reusable and maintainable components.
- Provide smooth loading and transition experiences.
- Handle API errors properly.
- Support the camera workflows described in the README.
- Build successfully using `npm run build`.

Do not generate the entire application as one enormous component.

Do not use mock data as if it were real production data.

Do not silently skip incomplete backend integrations.

Start by inspecting the repository and producing the implementation plan. Then implement Phase 1 and continue phase by phase, keeping the application runnable throughout development.

At the end, provide:
1. Implemented features.
2. Created and modified files.
3. Dependencies added.
4. API endpoints integrated.
5. Backend endpoints still missing.
6. Commands to run the frontend.
7. Build and test results.

**Primary objective: Deliver a polished, maintainable, secure, and fully integrated React frontend for the Face Recognition Attendance Management System.**