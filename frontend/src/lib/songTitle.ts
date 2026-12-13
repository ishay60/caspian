import { createContext } from 'react';

/** The title of the song on screen, for parts deep in the view that look it up (the tab player). */
export const SongTitleContext = createContext<string>('');
