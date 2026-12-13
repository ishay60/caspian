import { render, screen, fireEvent } from '@testing-library/react';
import { expect, test, vi } from 'vitest';
import { BottomSheet } from './BottomSheet';

function setup() {
  const onClose = vi.fn();
  render(<BottomSheet label="Am" closeLabel="Close" onClose={onClose}><p>body</p></BottomSheet>);
  return onClose;
}

test('the close button closes the sheet', () => {
  const onClose = setup();
  fireEvent.click(screen.getByRole('button', { name: 'Close' }));
  expect(onClose).toHaveBeenCalledTimes(1);
});

test('a tap outside the sheet closes it', () => {
  const onClose = setup();
  fireEvent.click(screen.getByTestId('sheet-backdrop'));
  expect(onClose).toHaveBeenCalledTimes(1);
});

test('Escape closes the sheet', () => {
  const onClose = setup();
  fireEvent.keyDown(document, { key: 'Escape' });
  expect(onClose).toHaveBeenCalledTimes(1);
});

test('a swipe down from the top closes it, a short one does not', () => {
  const onClose = setup();
  const sheet = screen.getByRole('dialog', { name: 'Am' });
  fireEvent.touchStart(sheet, { touches: [{ clientY: 100 }] });
  fireEvent.touchMove(sheet, { touches: [{ clientY: 130 }] });
  fireEvent.touchEnd(sheet);
  expect(onClose).not.toHaveBeenCalled();
  fireEvent.touchStart(sheet, { touches: [{ clientY: 100 }] });
  fireEvent.touchMove(sheet, { touches: [{ clientY: 260 }] });
  fireEvent.touchEnd(sheet);
  expect(onClose).toHaveBeenCalledTimes(1);
});
