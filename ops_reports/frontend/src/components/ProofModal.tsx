import { useEffect, useRef, useState } from 'react';
import type { Passenger } from '../lib/types';

interface Props {
  leader: string;
  subtitle: string;
  photos: string[];
  passengers: Passenger[];
  onClose: () => void;
}

/** Proof-of-attendance window: photos on top, passenger list below. */
export function ProofModal({ leader, subtitle, photos, passengers, onClose }: Props) {
  const [active, setActive] = useState(0);
  const dialog = useRef<HTMLDivElement>(null);

  useEffect(() => {
    // Capture phase, so Escape closes this window and not the record drawer behind it.
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') { event.stopPropagation(); onClose(); }
    };
    window.addEventListener('keydown', onKey, true);
    dialog.current?.focus();
    return () => window.removeEventListener('keydown', onKey, true);
  }, [onClose]);

  const shown = photos[active];
  return (
    <div className="modal-back as-side" onClick={onClose}>
      <div className="modal" role="dialog" aria-modal="true" aria-labelledby="proof-title" tabIndex={-1} ref={dialog} onClick={event => event.stopPropagation()}>
        <header className="modal-head">
          <div>
            <h3 id="proof-title">Proof of attendance</h3>
            <p className="sub">{leader} · {subtitle}</p>
          </div>
          <button type="button" className="btn ghost" onClick={onClose}>Close</button>
        </header>

        <div className="modal-body">
        {photos.length ? (
          <div>
            <a className="modal-main" href={shown} target="_blank" rel="noreferrer" aria-label="Open this photo full screen">
              <img data-full-screen src={shown} alt={`Photo ${active + 1} of ${photos.length}`} />
            </a>
            {photos.length > 1 ? (
              <div className="modal-thumbs">
                {photos.map((src, index) => (
                  <button type="button" key={src} className={index === active ? 'on' : ''} onClick={() => setActive(index)} aria-label={`Show photo ${index + 1}`} aria-pressed={index === active}>
                    <img src={src} alt="" loading="lazy" />
                  </button>
                ))}
              </div>
            ) : null}
          </div>
        ) : (
          <p className="sub">No photos are attached to this record in the CarGo portal.</p>
        )}

        <section className="modal-people">
          <h4>Passengers ({passengers.length})</h4>
          {passengers.length ? (
            <ol>
              {passengers.map((passenger, index) => (
                <li key={`${passenger.name}-${index}`}>
                  <span>{passenger.name || '(No name)'}</span>
                  {passenger.cop_id != null ? <span className="sub">COP ID {passenger.cop_id}</span> : null}
                </li>
              ))}
            </ol>
          ) : <p className="sub">No passenger names on this record.</p>}
        </section>
        </div>
      </div>
    </div>
  );
}
