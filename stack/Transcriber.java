// Decodes RSProx recordings to text, all in one JVM: RSProx's own command makes its decoders and asks for the cache again for each,
// seconds where a recording takes some milliseconds. Transcriber <list>: a file that names a <name>.bin a line, by its path from
// ~/.rsprox/binary; the text is <name>.txt beside it. Prints "recording <line> at" as it begins one, then "recording <line> decoded" or
// "recording <line> refused <why>": where the JVM ends itself, the last one begun is what ended it (stack/desktop.py, transcripts).

import io.netty.buffer.ByteBufAllocator;
import java.lang.reflect.Field;
import java.lang.reflect.Proxy;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Locale;
import net.rsprox.cache.resolver.HistoricCacheResolver;
import net.rsprox.proxy.ProxyService;
import net.rsprox.proxy.cache.CachedCaches;
import net.rsprox.proxy.cli.TranscribeCommand;
import net.rsprox.proxy.filters.DefaultPropertyFilterSetStore;
import net.rsprox.proxy.huffman.HuffmanProvider;
import net.rsprox.proxy.settings.DefaultSettingSetStore;
import net.rsprox.proxy.util.TranscribeCallback;

public final class Transcriber
{
	public static void main(String[] args) throws Exception
	{
		Locale.setDefault(Locale.US);
		Path home = Path.of(System.getProperty("user.home"), ".rsprox");
		HuffmanProvider.INSTANCE.load();
		ProxyService service = new ProxyService(ByteBufAllocator.DEFAULT);   // never started: it opens no port and only holds what a decode reads
		set(service, "filterSetStore", DefaultPropertyFilterSetStore.Companion.load(home.resolve("filters")));
		set(service, "settingsStore", DefaultSettingSetStore.Companion.load(home.resolve("settings")));
		CachedCaches caches = new CachedCaches(new HistoricCacheResolver());
		TranscribeCallback quiet = (TranscribeCallback) Proxy.newProxyInstance(Transcriber.class.getClassLoader(), new Class<?>[]{TranscribeCallback.class},
			(proxy, method, a) -> method.getReturnType() == boolean.class ? false : null);   // isCancelled: never
		List<String> names = Files.readAllLines(Path.of(args[0]));
		for (int i = 0; i < names.size(); i++)
		{
			say(i, "at");
			String how = "decoded";
			try
			{
				TranscribeCommand.Companion.transcribe(service, home.resolve("binary").resolve(names.get(i)).toFile(), caches, quiet);
			}
			catch (Throwable e)
			{
				how = "refused " + e.toString().replaceAll("\\s+", " ");
			}
			say(i, how);
		}
		System.exit(0);   // RSProx's own threads would keep it alive
	}

	/** A line of its own, in one write: RSProx's threads log to the same output. */
	static void say(int i, String what)
	{
		System.out.print("\nrecording " + i + " " + what + "\n");
		System.out.flush();
	}

	/** What ProxyService.start sets, besides starting the proxy. */
	static void set(ProxyService service, String name, Object value) throws ReflectiveOperationException
	{
		Field f = ProxyService.class.getDeclaredField(name);
		f.setAccessible(true);
		f.set(service, value);
	}
}
