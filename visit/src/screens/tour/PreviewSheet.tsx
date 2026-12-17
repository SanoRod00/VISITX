import { useEffect, useRef } from 'react';
import { Navigate, useNavigate, useParams } from 'react-router-dom';
import { ChevronDown } from 'lucide-react';
import { forVisitors } from '../../audio/index.ts';
import { Sheet } from '../../components/Sheet';
import { useTour } from '../../state/tour';
import { stopPicture } from '../TourHomeScreen';
import { guidePictures } from './pictureGuide';

// A look at another stop, from "Coming up" or the stop list. The visitor stays with the guide
// unless they choose "Go to this stop".
export function PreviewSheet() {
  const { position: param } = useParams();
  const tour = useTour();
  const navigate = useNavigate();
  const headingRef = useRef<HTMLHeadingElement>(null);
  const position = Number(param);
  const stop = tour.data?.stops.find((s) => s.position === position);

  useEffect(() => headingRef.current?.focus(), [position]);

  if (!stop || !tour.data) return <Navigate to="/tour" replace />;
  const src = stopPicture(tour.joinCode, stop);
  const alt = guidePictures(tour.joinCode, stop.position)?.[0]?.alt ?? '';

  const back = () => navigate('/tour');
  const goThere = () => {
    if (tour.followGuide) tour.setFollowGuide(false);
    tour.goTo(stop.position);
    navigate('/tour/stop', { replace: true });
  };

  return (
    <Sheet label={`Preview of stop ${stop.position}`} onClose={back} className="preview-sheet">
      {(close) => (
        <>
          <div className="sheet-top">
            <button type="button" className="sheet-close" onClick={close}>
              <ChevronDown aria-hidden="true" size={22} strokeWidth={2.4} />
              Close
            </button>
          </div>
          <p className="sheet-note">
            Preview. Your guide is at stop {tour.guidePosition}; you stay with them.
          </p>
          <p className="tabpage-eyebrow">
            Stop {stop.position} of {tour.data!.stops.length}
          </p>
          <h1 ref={headingRef} tabIndex={-1} className="sheet-title">
            {stop.title}
          </h1>
          {src && <img className="sheet-picture" src={src} alt={alt} />}
          <p className="sheet-text">{forVisitors(stop.simpleText || stop.text)}</p>
          <div className="sheet-actions">
            <button type="button" className="pill-button is-quiet" onClick={goThere}>
              Go to this stop
            </button>
          </div>
        </>
      )}
    </Sheet>
  );
}
