import { ThemeProvider } from './context/ThemeContext';
import { ChatProvider } from './context/ChatContext';
import ChatMode from './components/ChatMode';

export default function App() {
  return (
    <ThemeProvider>
      <ChatProvider>
        <div className="app h-screen flex flex-col bg-[var(--bg-primary)]">
          <main className="app-main flex-1 overflow-hidden relative">
            <ChatMode />
          </main>
        </div>
      </ChatProvider>
    </ThemeProvider>
  );
}
