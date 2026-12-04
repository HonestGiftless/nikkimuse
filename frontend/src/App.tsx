import { useState } from 'react';
import { Search, Play, Music2 } from 'lucide-react';

const API = import.meta.env.VITE_API_URL;

type Track = {
  id: string;
  title: string;
  artist: string;
  source: string;
  edition: string;
  preview_url?: string;
  artwork?: string;
};

export default function App() {
  const [query, setQuery] = useState('');
  const [tracks, setTracks] = useState<Track[]>([]);
  const [loading, setLoading] = useState(false);
  const [current, setCurrent] = useState<Track | null>(null);
  const [error, setError] = useState('');

  async function search() {
    if (!query.trim()) return;

    setLoading(true);
    setError('');

    try {
      const response = await fetch(
        `${API}/api/search?q=${encodeURIComponent(query)}`,
      );

      if (!response.ok) throw new Error('Search failed');

      const data = await response.json();
      setTracks(data.results || []);
    } catch {
      setError('Не удалось подключиться к музыкальному серверу.');
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className='app'>
      <header>
        <div className='logo'>
          <Music2 />
          <span>
            Nikki<span className='purple'>MUSE</span>
          </span>
        </div>
      </header>

      <section className='hero'>
        <p className='eyebrow'>MUSIC WITHOUT BORDERS</p>

        <h1>
          Find your music.
          <br />
          <span>Feel every line.</span>
        </h1>

        <div className='search'>
          <Search />
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && search()}
            placeholder='Название песни или исполнитель'
          />
          <button onClick={search} disabled={loading}>
            {loading ? 'Поиск...' : 'Найти'}
          </button>
        </div>

        <p className='hint'>Explicit tracks are not filtered.</p>
      </section>

      {error && <p className='error'>{error}</p>}

      <section className='results'>
        <h2>Результаты поиска</h2>

        {tracks.map((track) => (
          <article className='track' key={track.id}>
            <div className='artwork'>
              {track.artwork ? <img src={track.artwork} alt='' /> : <Music2 />}
            </div>

            <div className='track-info'>
              <strong>{track.title}</strong>
              <small>{track.artist}</small>
              <small>{track.edition}</small>
            </div>

            <button
              className='play'
              onClick={() => setCurrent(track)}
              title='Выбрать трек'
            >
              <Play size={18} />
            </button>
          </article>
        ))}
      </section>

      <footer>
        <span>NikkiMUSE</span>
        <span>Original versions first.</span>
      </footer>

      {current && (
        <div className='player'>
          <div>
            <strong>{current.title}</strong>
            <small>{current.artist}</small>
          </div>

          <audio controls autoPlay src={current.preview_url} />
        </div>
      )}
    </main>
  );
}
