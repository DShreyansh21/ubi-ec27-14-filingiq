export function Loading({ label = "Loading" }) {
  return (
    <div className="state" role="status">
      <span className="spinner" aria-hidden="true" />
      {label}
    </div>
  );
}

export function ErrorBox({ error, onRetry }) {
  return (
    <div className="state state-error" role="alert">
      <p>{error.message}</p>
      {onRetry && (
        <button type="button" className="button" onClick={onRetry}>
          Try again
        </button>
      )}
    </div>
  );
}

export function Empty({ title, children }) {
  return (
    <div className="state">
      <strong>{title}</strong>
      {children && <p>{children}</p>}
    </div>
  );
}

// Shows loading, error or empty for a useApi result; otherwise renders the children with the data.
export function Async({ request, isEmpty = (d) => Array.isArray(d) && !d.length, empty, children }) {
  if (request.error) return <ErrorBox error={request.error} onRetry={request.reload} />;
  if (request.loading || !request.data) return <Loading />;
  if (isEmpty(request.data)) return empty || <Empty title="Nothing here yet" />;
  return children(request.data);
}
