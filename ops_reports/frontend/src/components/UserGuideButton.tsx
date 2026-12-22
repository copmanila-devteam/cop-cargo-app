/** Book button at the top of a report page. Opens the user guide with the steps for the signed-in person's own role. */
export function UserGuideButton() {
  return (
    <a href="/user-guide/" className="user-guide-open" title="User guide" aria-label="User guide">
      <svg className="user-guide-icon" viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" focusable="false">
        <path fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"
          d="M2 5.5C4 4.5 7 4.3 12 6c5-1.7 8-1.5 10-.5v13c-2-1-5-1.2-10 .5-5-1.7-8-1.5-10-.5zM12 6v13.5" />
      </svg>
      <span className="user-guide-label">User guide</span>
    </a>
  );
}
