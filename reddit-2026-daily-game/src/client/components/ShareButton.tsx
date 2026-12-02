import { showToast } from '@devvit/web/client';

import { shareComment, type Puzzle } from '../../shared/puzzle';

type ShareButtonProps = {
  puzzle: Puzzle;
  path: number[] | null;
  moves: number | null;
  streak: number;
  label: string;
  className?: string;
};

const copyText = async (text: string): Promise<boolean> => {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    try {
      const area = document.createElement('textarea');
      area.value = text;
      area.style.position = 'fixed';
      area.style.top = '-1000px';
      area.style.opacity = '0';
      document.body.appendChild(area);
      area.focus();
      area.select();
      const ok = document.execCommand('copy');
      area.remove();
      return ok;
    } catch {
      return false;
    }
  }
};

/** One tap: the day's emoji grid on the clipboard, ready for the post comments. */
export const ShareButton = ({
  puzzle,
  path,
  moves,
  streak,
  label,
  className,
}: ShareButtonProps) => {
  const share = async (): Promise<void> => {
    const text = shareComment(puzzle, path, { moves, streak });
    const ok = await copyText(text);
    if (ok) {
      showToast({ text: 'Copied — paste it in the comments', appearance: 'success' });
    } else {
      showToast('Copy is blocked here — take a screenshot instead');
    }
  };

  return (
    <button
      type="button"
      className={className ?? 'rg-btn rg-cta min-h-11 px-4 text-[14px]'}
      onClick={() => {
        void share();
      }}
    >
      {label}
    </button>
  );
};
