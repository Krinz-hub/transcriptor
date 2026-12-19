const paths = {
  folder: 'M3 7V5a2 2 0 0 1 2-2h5l2 3h7a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7Z M3 10h18',
  settings:
    'M10 2h4l.7 2.6 2 .9 2.5-1.1 2.1 3.7-2 1.9v4l2 1.9-2.1 3.7-2.5-1.1-2 .9L14 22h-4l-.7-2.6-2-.9-2.5 1.1-2.1-3.7 2-1.9v-4l-2-1.9 2.1-3.7 2.5 1.1 2-.9Z M15.4 12a3.4 3.4 0 1 1-6.8 0 3.4 3.4 0 1 1 6.8 0',
  globe: 'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M2 12h20M12 2q-9 10 0 20 9-10 0-20',
  down: 'm6 9 6 6 6-6',
  left: 'm15 6-6 6 6 6',
  right: 'm9 6 6 6-6 6',
  upload: 'M12 16V3m-5 5 5-5 5 5M3 15v4a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-4',
  download: 'M12 3v13m-5-5 5 5 5-5M3 16v3a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-3',
  playCircle: 'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0 M10 8l6 4-6 4Z',
  play: 'M6 4l14 8-14 8Z',
  pause: 'M7 4v16M17 4v16',
  volume: 'M3 9h4l5-5v16l-5-5H3ZM16 8q4 4 0 8m3-11q6 7 0 14',
  mute: 'M3 9h4l5-5v16l-5-5H3ZM17 9l5 6m0-6-5 6',
  lock: 'M5 10h14v11H5ZM8 10V7a4 4 0 0 1 8 0v3M12 15v2',
  check: 'm5 12 5 5L20 7',
  close: 'M6 6l12 12M6 18 18 6',
  plus: 'M12 4v16M4 12h16',
  refresh: 'M21 4v6h-6M3 20v-6h6M21 10a9 9 0 0 0-17-2m-1 6a9 9 0 0 0 17 2',
  captions: 'M2 5h20v14H2ZM6 10h4m4 0h3m-11 4h12',
  styles: 'M3 5h18m-18 7h18M3 19h18M8 3v4m9 3v4m-8 3v4',
  animation: 'M10 5l11 7-11 7ZM3 8h3M1 12h5M3 16h3',
  trash: 'M3 6h18M9 6V3h6v3M5 6l1 15h12l1-15M10 10v7m4-7v7',
}
export const icon = (key) =>
  `<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linejoin="round" stroke-linecap="round" stroke-width="1.8"><path d="${paths[key]}"/></svg>`
