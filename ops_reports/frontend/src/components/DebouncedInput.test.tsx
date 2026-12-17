// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { DebouncedInput } from './DebouncedInput';

afterEach(() => { cleanup(); vi.useRealTimers(); });

describe('DebouncedInput', () => {
  it('reports only the last value, after the pause', () => {
    vi.useFakeTimers();
    const onValue = vi.fn();
    render(<DebouncedInput value="" onValue={onValue} delayMs={50} aria-label="Search" />);
    const searchBox = screen.getByLabelText('Search');
    fireEvent.change(searchBox, { target: { value: 'ma' } });
    fireEvent.change(searchBox, { target: { value: 'main' } });
    expect(onValue).not.toHaveBeenCalled();
    vi.advanceTimersByTime(50);
    expect(onValue.mock.calls).toEqual([['main']]);
  });
});
