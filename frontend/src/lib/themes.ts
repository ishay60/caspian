/** Theme definitions for Caspian. Each theme defines CSS custom property values. */

export interface Theme {
  id: string;
  name: string;
  /** Short preview description */
  desc: string;
  vars: Record<string, string>;
}

/**
 * Cassette-inlay world. A tape-oxide "cover" field owns the top of the page;
 * below it is cool label stock. The only other hues are the five harmonic
 * functions, printed as stripes. Any hue you see means something.
 */
export const themes: Theme[] = [
  {
    id: 'day',
    name: 'Day',
    desc: 'Label stock under lamp light',
    vars: {
      '--color-bg': '#EDF1F2',
      '--color-surface': '#F8FAFA',
      '--color-surface-2': '#E3E9EB',
      '--color-border': '#D3DCDE',
      '--color-border-strong': '#AEBBBF',
      '--color-text': '#122127',
      '--color-text-secondary': '#2E4148',
      '--color-neutral': '#56666B',
      '--color-staff-line': '#A9B7BB',
      '--color-accent': '#122127',
      '--color-primary': '#122127',
      '--color-on-accent': '#F8FAFA',
      '--color-diatonic': '#1C7254',
      '--color-secondary-dom': '#7A3FB0',
      '--color-borrowed': '#8F5309',
      '--color-diminished': '#B83325',
      '--color-deceptive': '#1B68A0',
      '--shadow-pop': '0 12px 32px -12px rgba(18, 33, 39, 0.28), 0 0 0 1px rgba(18, 33, 39, 0.08)',
      '--color-cover': '#2B1A14',
      '--color-cover-2': '#3A251D',
      '--color-cover-rule': '#4D3328',
      '--color-on-cover': '#F3EEE9',
      '--color-on-cover-muted': '#C4B2A7',
      '--stripe-diatonic': '#5FC39B',
      '--stripe-secondary-dom': '#B48BEA',
      '--stripe-borrowed': '#E3A24A',
      '--stripe-diminished': '#F07A6B',
      '--stripe-deceptive': '#5FAEE6',
      '--stripe-other': '#9C8F88',
      'color-scheme': 'light',
    },
  },
  {
    id: 'night',
    name: 'Night',
    desc: 'Dim room, low glare',
    vars: {
      '--color-bg': '#0E1A1F',
      '--color-surface': '#14242A',
      '--color-surface-2': '#1B2F36',
      '--color-border': '#273C44',
      '--color-border-strong': '#3E565E',
      '--color-text': '#E3ECEE',
      '--color-text-secondary': '#B7C6CA',
      '--color-neutral': '#8FA3A9',
      '--color-staff-line': '#3E565E',
      '--color-accent': '#E3ECEE',
      '--color-primary': '#E3ECEE',
      '--color-on-accent': '#0E1A1F',
      '--color-diatonic': '#5FC39B',
      '--color-secondary-dom': '#B48BEA',
      '--color-borrowed': '#E3A24A',
      '--color-diminished': '#F07A6B',
      '--color-deceptive': '#5FAEE6',
      '--shadow-pop': '0 16px 40px -12px rgba(0, 0, 0, 0.6), 0 0 0 1px rgba(227, 236, 238, 0.08)',
      '--color-cover': '#33201A',
      '--color-cover-2': '#422A21',
      '--color-cover-rule': '#5A3D31',
      '--color-on-cover': '#F3EEE9',
      '--color-on-cover-muted': '#C4B2A7',
      '--stripe-diatonic': '#5FC39B',
      '--stripe-secondary-dom': '#B48BEA',
      '--stripe-borrowed': '#E3A24A',
      '--stripe-diminished': '#F07A6B',
      '--stripe-deceptive': '#5FAEE6',
      '--stripe-other': '#9C8F88',
      'color-scheme': 'dark',
    },
  },
];

export type VizMode = 'staff' | 'piano' | 'guitar' | 'all';

export const vizModes: { id: VizMode; label: string }[] = [
  { id: 'all', label: 'All' },
  { id: 'staff', label: 'Staff' },
  { id: 'piano', label: 'Piano' },
  { id: 'guitar', label: 'Guitar' },
];
