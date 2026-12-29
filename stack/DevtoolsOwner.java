// The owner check of a test desktop's devtools endpoint (tools/track.sh desktop_start compiles it into the template once per
// source into a jar and names it in every JVM of the instance through JAVA_TOOL_OPTIONS, as -javaagent: the one option that puts
// a class on the system class path the JDK loads a provider from, which the client's own -cp and a boot class path cannot).
//
// The JDK's HttpServer provider, -Dcom.sun.net.httpserver.HttpServerProvider=DevtoolsOwner: its servers are the JDK's own,
// each context filtered on the devtools port of -Dosrstest.devtools=<port>:<guard file>. The guard file, read on every request,
// holds the SHA-256 of the key stack/desktop.py start made and printed: a request is answered only when it carries
// "Authorization: Bearer <key>", any other gets 401, and no file here gives the key to who knows the port alone, as a script of
// a run that had the port before. tools/list, which reads nothing of the client's, needs none. The devtools plugin binds
// 127.0.0.1, which every local process reaches: the key is what makes the endpoint answer its owner alone. Requests to any
// other port pass unchanged.
// The plugin interrupts the active tool on every tools/call (it assumes one caller), and the owner has two (the run and its
// keeper, desktop_login.py keep): tools/call requests run one at a time, in arrival order, so no call preempts another; a
// notification (notifications/cancelled) passes at once, so a caller's cancel still reaches its call.
// Every tools/call is answered within WAIT past its own timeoutMs, its wait for the call ahead included: the handler answers
// into a buffer, and a handler that has not returned by then (a hung plugin, a stream that never ends) is answered with an
// error, whatever bridge sent the call; the call is left to the plugin, which the next call interrupts.
// GET /window/fixed on that port, under the same key, sets a logged-in client's window mode as a new client has it (RuneLite's
// client.runScript of settings_client_mode): the login tells the server the mode, and a new account's first login makes it
// resizable, so without this no second login of a client is given the gameframe of its first.
// GET /chatbox/closed closes and unloads the chatbox of a client at its login screen. The client keeps the gameframe it had until
// the next login replaces it, and runs its scripts there once more with the vars cleared: a chatbox left with a dialogue open, or
// noted in another window mode, then sets the private chat filter to those vars' 0, which the server takes for the player's choice.
// GET /login/page answers the number of the login page the client is on and what it reads, a line each.
//
// A test desktop opens no URL (Privacy: no desktop contacts Jagex or RuneScape, not even through the user's browser): the
// client's refusal pages have buttons that open secure.runescape.com, the game client through java.awt.Desktop.browse and
// RuneLite's LinkBrowser through xdg-open (Linux) or Desktop.browse. premain rewrites java.awt.Desktop's browse, open, edit,
// print, mail and browseFileDirectory to log the refused target and return, and ProcessBuilder's start (Runtime.exec's too) to
// refuse any non-java command holding a URL (rundll32 url.dll, cmd start, xdg-open): each refusal is a "[osrs-test] refused URL"
// line appended to the file -Dosrstest.refusals names (track.sh: state/<slug>/refused-urls.log; the RuneLite client is a
// grandchild JVM whose stdout no log keeps), else on stdout. Returning, not throwing: LinkBrowser answers a failed browse
// with a modal dialog.
//
// RSProx's proxy decodes the names of the whole cache anew at each login (BinaryBlob.hookLiveTranscriber makes an OldSchoolCache of its own), 200 MB
// its heap grows by, and a desktop logs in once a scenario. Two caches of one master index are equal by their own equals and only read once decoded:
// each login is given the first of its equals, which RSProx's DecoderLoader keeps anyway.

import com.sun.net.httpserver.Filter;
import com.sun.net.httpserver.HttpContext;
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpHandler;
import com.sun.net.httpserver.HttpServer;
import com.sun.net.httpserver.HttpsServer;
import com.sun.net.httpserver.spi.HttpServerProvider;
import com.sun.net.httpserver.Headers;
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.lang.instrument.ClassFileTransformer;
import java.lang.instrument.Instrumentation;
import java.security.ProtectionDomain;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.function.Consumer;
import jdk.internal.org.objectweb.asm.ClassReader;
import jdk.internal.org.objectweb.asm.ClassVisitor;
import jdk.internal.org.objectweb.asm.ClassWriter;
import jdk.internal.org.objectweb.asm.MethodVisitor;
import jdk.internal.org.objectweb.asm.Opcodes;
import java.math.BigInteger;
import java.net.InetSocketAddress;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.locks.ReentrantLock;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

public final class DevtoolsOwner extends HttpServerProvider
{
	static final String[] OWNER = System.getProperty("osrstest.devtools", "").split(":", 2);

	static final int CLIENT_MODE = 3998, FIXED = 0;   // [clientscript,settings_client_mode](int $mode)
	static Instrumentation instrumentation;

	static final int CHATBOX = 162;

	interface Act
	{
		void on(Class<?> api, Object client) throws Exception;   // net.runelite.api.Client and the one that runs
	}

	static void fixed(HttpExchange x) throws IOException
	{
		onClient(x, (api, client) -> api.getMethod("runScript", Object[].class).invoke(client, (Object) new Object[]{CLIENT_MODE, FIXED}));
	}

	static void closed(HttpExchange x) throws IOException
	{
		onClient(x, (api, client) ->
		{
			Class<?> node = api.getClassLoader().loadClass("net.runelite.api.WidgetNode");
			Object chatbox = null;
			for (Object n : (Iterable<?>) api.getMethod("getComponentTable").invoke(client))
			{
				chatbox = node.getMethod("getId").invoke(n).equals(CHATBOX) ? n : chatbox;
			}
			if (chatbox != null)   // none: the client was never logged in, or its chatbox is closed already
			{
				api.getMethod("closeInterface", node, boolean.class).invoke(client, chatbox, true);
			}
		});
	}

	/** The number of the login page the client is on and what it reads, a line each. */
	static void page(HttpExchange x) throws IOException
	{
		StringBuilder said = new StringBuilder();
		onClient(x, (api, client) ->
		{
			said.append(api.getMethod("getLoginIndex").invoke(client));
			for (java.lang.reflect.Field f : client.getClass().getClassLoader().loadClass(LoginPage.holder(client.getClass())).getDeclaredFields())
			{
				if (f.getType() == String.class && java.lang.reflect.Modifier.isStatic(f.getModifiers()))
				{
					f.setAccessible(true);
					String text = f.get(null) == null ? "" : ((String) f.get(null)).trim();
					said.append(text.contains(" ") ? "\n" + text : "");   // one word is what was typed, or the characters a field takes
				}
			}
		}, said);
	}

	/** A class of its own: ASM is not exported to this one's until premain has run. */
	static final class LoginPage
	{
		/** The class whose field the page's number is. What the page reads is in its other fields, whose names each client build changes. */
		static String holder(Class<?> client) throws IOException
		{
			String[] holder = {null};
			try (InputStream b = client.getResourceAsStream("/" + client.getName().replace('.', '/') + ".class"))
			{
				new ClassReader(b.readAllBytes()).accept(new ClassVisitor(NoBrowser.API)
				{
					@Override
					public MethodVisitor visitMethod(int acc, String n, String desc, String sig, String[] ex)
					{
						return !n.equals("getLoginIndex") ? null : new MethodVisitor(NoBrowser.API)
						{
							@Override
							public void visitFieldInsn(int op, String owner, String f, String of)
							{
								holder[0] = owner.replace('/', '.');
							}
						};
					}
				}, 0);
			}
			return holder[0];
		}
	}

	static void onClient(HttpExchange x, Act act) throws IOException
	{
		onClient(x, act, new StringBuilder("done"));
	}

	/** Answers once the act has run on the client's thread: 200 and what it said, or 500 and why not. */
	static void onClient(HttpExchange x, Act act, CharSequence said) throws IOException
	{
		String failed;
		try
		{
			Class<?> runelite = null;
			for (Class<?> c : instrumentation.getAllLoadedClasses())
			{
				runelite = c.getName().equals("net.runelite.client.RuneLite") ? c : runelite;
			}
			ClassLoader l = runelite.getClassLoader();
			Object injector = runelite.getMethod("getInjector").invoke(null);
			java.lang.reflect.Method get = l.loadClass("com.google.inject.Injector").getMethod("getInstance", Class.class);
			Class<?> thread = l.loadClass("net.runelite.client.callback.ClientThread"), api = l.loadClass("net.runelite.api.Client");
			Object client = get.invoke(injector, api);
			CompletableFuture<String> done = new CompletableFuture<>();
			thread.getMethod("invokeLater", Runnable.class).invoke(get.invoke(injector, thread), (Runnable) () ->
			{
				try
				{
					act.on(api, client);
					done.complete("");
				}
				catch (Throwable e)
				{
					done.complete("" + (e.getCause() == null ? e : e.getCause()));
				}
			});
			failed = done.get(WAIT, TimeUnit.MILLISECONDS);
		}
		catch (Exception e)
		{
			failed = "" + e;
		}
		answer(x, failed.isEmpty() ? 200 : 500, "text/plain", (failed.isEmpty() ? "" + said : "not done: " + failed).getBytes(StandardCharsets.UTF_8));
	}

	public static void premain(String args, Instrumentation inst) throws Exception
	{
		instrumentation = inst;
		inst.redefineModule(Object.class.getModule(), Set.of(), Map.of("jdk.internal.org.objectweb.asm", Set.of(DevtoolsOwner.class.getModule())), Map.of(), Set.of(), Map.of());
		inst.addTransformer(new NoBrowser(), true);
		inst.addTransformer(new OneCache());
		for (Class<?> c : inst.getAllLoadedClasses())
		{
			if (c.getName().equals("java.awt.Desktop") || c == ProcessBuilder.class)
			{
				inst.retransformClasses(c);
			}
		}
	}

	// what the rewritten Desktop and ProcessBuilder call, reached by reflection from the boot classes (they cannot link to an agent's class)
	public static final Consumer<Object> REFUSE = DevtoolsOwner::refuse;

	static void refuse(Object target)
	{
		if (target instanceof List)   // a ProcessBuilder's command
		{
			List<?> c = (List<?>) target;
			String p = c.isEmpty() ? "" : String.valueOf(c.get(0)).toLowerCase();
			p = p.substring(Math.max(p.lastIndexOf('/'), p.lastIndexOf('\\')) + 1).replaceFirst("\\.exe$", "");
			if (p.equals("java") || p.equals("javaw") || c.stream().noneMatch(a -> String.valueOf(a).contains("://")))
			{
				return;
			}
			log(String.join(" ", c.stream().map(String::valueOf).toArray(String[]::new)));
			DevtoolsOwner.<RuntimeException>sneak(new IOException("a test desktop opens no URL"));
		}
		log(String.valueOf(target));
	}

	static synchronized void log(String target)
	{
		String line = "[osrs-test] refused URL: " + target, f = System.getProperty("osrstest.refusals");
		try
		{
			if (f != null)
			{
				Files.writeString(Path.of(f), line + System.lineSeparator(), StandardCharsets.UTF_8, java.nio.file.StandardOpenOption.CREATE, java.nio.file.StandardOpenOption.APPEND);
				return;
			}
		}
		catch (IOException | RuntimeException e)
		{
			line += " (not written to " + f + ": " + e + ")";
		}
		System.out.println(line);
	}

	@SuppressWarnings("unchecked")
	static <T extends Throwable> void sneak(Throwable t) throws T
	{
		throw (T) t;
	}

	static final Map<Object, Object> CACHES = new java.util.concurrent.ConcurrentHashMap<>();

	/** The first of the caches equal to this one: what the rewritten BinaryBlob calls on each it makes. */
	public static Object first(Object cache)
	{
		Object was = CACHES.putIfAbsent(cache, cache);
		return was == null ? cache : was;
	}

	static final class OneCache implements ClassFileTransformer
	{
		static final String CACHE = "net/rsprox/cache/OldSchoolCache";

		@Override
		public byte[] transform(Module m, ClassLoader l, String name, Class<?> c, ProtectionDomain d, byte[] b)
		{
			if (!"net/rsprox/proxy/binary/BinaryBlob".equals(name))
			{
				return null;
			}
			boolean[] found = {false};
			ClassReader r = new ClassReader(b);
			ClassWriter w = new ClassWriter(r, ClassWriter.COMPUTE_MAXS);   // no frames computed: the inserted code has no branch
			try
			{
				r.accept(new ClassVisitor(NoBrowser.API, w)
				{
					@Override
					public MethodVisitor visitMethod(int acc, String n, String desc, String sig, String[] ex)
					{
						return new MethodVisitor(NoBrowser.API, super.visitMethod(acc, n, desc, sig, ex))
						{
							@Override
							public void visitMethodInsn(int op, String owner, String called, String of, boolean itf)
							{
								super.visitMethodInsn(op, owner, called, of, itf);
								if (op == Opcodes.INVOKESPECIAL && owner.equals(CACHE) && called.equals("<init>"))   // new, dup, its arguments, this: the cache is on the stack
								{
									found[0] = true;
									super.visitMethodInsn(Opcodes.INVOKESTATIC, "DevtoolsOwner", "first", "(Ljava/lang/Object;)Ljava/lang/Object;", false);
									super.visitTypeInsn(Opcodes.CHECKCAST, CACHE);
								}
							}
						};
					}
				}, 0);
			}
			catch (Throwable e)
			{
				System.out.println("[osrs-test] " + e);
				found[0] = false;
			}
			if (!found[0])
			{
				System.out.println("[osrs-test] REFUSING: " + name + " makes no " + CACHE + " to share between logins: see OneCache in stack/DevtoolsOwner.java");
				Runtime.getRuntime().halt(3);   // a desktop that grows by each login would take the host's memory
			}
			return w.toByteArray();
		}
	}

	static final class NoBrowser implements ClassFileTransformer
	{
		static final int API = api();   // the newest ASM API of this JDK's ASM (JDK 11 has ASM6; a JDK 21 class's NestMembers needs ASM7)

		static int api()
		{
			for (int n = 9; ; n--)
			{
				try
				{
					return Opcodes.class.getField("ASM" + n).getInt(null);
				}
				catch (ReflectiveOperationException e)
				{
					if (n == 6)
					{
						throw new IllegalStateException("no ASM6 or newer in this JDK", e);
					}
				}
			}
		}

		static final Set<String> DESKTOP = Set.of("browse", "open", "edit", "print", "mail", "browseFileDirectory");
		static final String START = "([Ljava/lang/ProcessBuilder$Redirect;)Ljava/lang/Process;";   // every start, Runtime.exec's and startPipeline's, passes here

		@Override
		public byte[] transform(Module m, ClassLoader l, String name, Class<?> c, ProtectionDomain d, byte[] b)
		{
			boolean desk = "java/awt/Desktop".equals(name);
			if (!desk && !"java/lang/ProcessBuilder".equals(name))
			{
				return null;
			}
			try
			{
				ClassReader r = new ClassReader(b);
				ClassWriter w = new ClassWriter(r, ClassWriter.COMPUTE_MAXS);   // no frames computed: the inserted code has no branch
				r.accept(new ClassVisitor(API, w)
				{
					@Override
					public MethodVisitor visitMethod(int acc, String n, String desc, String sig, String[] ex)
					{
						MethodVisitor v = super.visitMethod(acc, n, desc, sig, ex);
						if (desk && (acc & (Opcodes.ACC_PUBLIC | Opcodes.ACC_STATIC)) == Opcodes.ACC_PUBLIC && DESKTOP.contains(n) && desc.endsWith(")V"))
						{
							v.visitCode();   // the whole body: REFUSE.accept(the target); return
							refuse(v, () -> { if (desc.startsWith("()")) v.visitLdcInsn("mailto:"); else v.visitVarInsn(Opcodes.ALOAD, 1); });
							v.visitInsn(Opcodes.RETURN);
							v.visitMaxs(0, 0);
							v.visitEnd();
							return null;
						}
						if (!desk && n.equals("start") && desc.equals(START))
						{
							return new MethodVisitor(API, v)
							{
								@Override
								public void visitCode()
								{
									super.visitCode();   // first: REFUSE.accept(command()), which throws for a refused one
									refuse(mv, () -> { mv.visitVarInsn(Opcodes.ALOAD, 0); mv.visitMethodInsn(Opcodes.INVOKEVIRTUAL, "java/lang/ProcessBuilder", "command", "()Ljava/util/List;", false); });
								}
							};
						}
						return v;
					}
				}, 0);
				return w.toByteArray();
			}
			catch (Throwable e)
			{
				System.out.println("[osrs-test] REFUSING: the URL refusal could not rewrite " + name + ": " + e);
				Runtime.getRuntime().halt(3);   // a desktop that could open a browser does not run
				return null;
			}
		}

		// ((Consumer) ClassLoader.getSystemClassLoader().loadClass("DevtoolsOwner").getField("REFUSE").get(null)).accept(<target>)
		static void refuse(MethodVisitor v, Runnable target)
		{
			v.visitMethodInsn(Opcodes.INVOKESTATIC, "java/lang/ClassLoader", "getSystemClassLoader", "()Ljava/lang/ClassLoader;", false);
			v.visitLdcInsn("DevtoolsOwner");
			v.visitMethodInsn(Opcodes.INVOKEVIRTUAL, "java/lang/ClassLoader", "loadClass", "(Ljava/lang/String;)Ljava/lang/Class;", false);
			v.visitLdcInsn("REFUSE");
			v.visitMethodInsn(Opcodes.INVOKEVIRTUAL, "java/lang/Class", "getField", "(Ljava/lang/String;)Ljava/lang/reflect/Field;", false);
			v.visitInsn(Opcodes.ACONST_NULL);
			v.visitMethodInsn(Opcodes.INVOKEVIRTUAL, "java/lang/reflect/Field", "get", "(Ljava/lang/Object;)Ljava/lang/Object;", false);
			v.visitTypeInsn(Opcodes.CHECKCAST, "java/util/function/Consumer");
			target.run();
			v.visitMethodInsn(Opcodes.INVOKEINTERFACE, "java/util/function/Consumer", "accept", "(Ljava/lang/Object;)V", true);
		}
	}

	final HttpServerProvider jdk = new sun.net.httpserver.DefaultHttpServerProvider();

	@Override
	public HttpServer createHttpServer(InetSocketAddress addr, int backlog) throws IOException
	{
		HttpServer s = new Owned(jdk.createHttpServer(addr, backlog));
		if (OWNER.length == 2 && addr != null && addr.getPort() == Integer.parseInt(OWNER[0]))   // the one port GATE asks the key on
		{
			s.createContext("/window/fixed", DevtoolsOwner::fixed);
			s.createContext("/chatbox/closed", DevtoolsOwner::closed);
			s.createContext("/login/page", DevtoolsOwner::page);
		}
		return s;
	}

	@Override
	public HttpsServer createHttpsServer(InetSocketAddress addr, int backlog) throws IOException
	{
		return jdk.createHttpsServer(addr, backlog);
	}

	static final ReentrantLock ONE = new ReentrantLock(true);
	static final Pattern CALL = Pattern.compile("\"method\"\\s*:\\s*\"tools/call\"");
	static final Pattern LIST = Pattern.compile("\"method\"\\s*:\\s*\"tools/list\"");

	static final long WAIT = 20_000;   // ms past a call's timeoutMs the endpoint has to answer it: below the bridge's ANSWER_WAIT, so its answer comes first
	static final Pattern TIMEOUT = Pattern.compile("\"timeoutMs\"\\s*:\\s*(\\d+)");
	static final Pattern STEP = Pattern.compile("\"tool\"\\s*:\\s*\"(\\w+)\"");   // one of a run_batch
	static final long STEP_WAIT = 5_000, WAIT_FOR = 10_000;   // the plugin's bound on its client thread, and a wait_for's timeoutMs when it names none

	/** ms a call may take by its own arguments: its timeoutMs, and of a run_batch what its steps may take one after another. */
	static long waits(String text)
	{
		long ms = 0, unsaid = 0;
		for (Matcher s = STEP.matcher(text); s.find(); )
		{
			ms += STEP_WAIT;
			unsaid += s.group(1).equals("wait_for") ? 1 : 0;
		}
		for (Matcher t = TIMEOUT.matcher(text); t.find(); unsaid--)
		{
			ms += Long.parseLong(t.group(1));
		}
		return ms + Math.max(0, unsaid) * WAIT_FOR;
	}

	static final Pattern ID = Pattern.compile("\"id\"\\s*:\\s*(\"[^\"]*\"|-?\\d+)");

	static void answer(HttpExchange x, int code, String contentType, byte[] b) throws IOException
	{
		x.getResponseHeaders().set("Content-Type", contentType);
		x.sendResponseHeaders(code, b.length == 0 ? -1 : b.length);
		if (b.length > 0)
		{
			x.getResponseBody().write(b);
		}
		x.close();
	}

	static void refuse(HttpExchange x, String why) throws IOException
	{
		x.getRequestBody().readAllBytes();
		answer(x, 401, "application/json", ("{\"jsonrpc\":\"2.0\",\"id\":null,\"error\":{\"code\":-32001,\"message\":\"" + why + "\"}}").getBytes(StandardCharsets.UTF_8));
	}

	static boolean keyed(String auth) throws IOException
	{
		try
		{
			byte[] of = MessageDigest.getInstance("SHA-256").digest(auth.replaceFirst("^Bearer ", "").getBytes(StandardCharsets.UTF_8));
			return String.format("%064x", new BigInteger(1, of)).equals(Files.readString(Path.of(OWNER[1])).trim());
		}
		catch (NoSuchAlgorithmException | NoSuchFileException e)   // no guard file: the desktop is being removed
		{
			return false;
		}
	}

	static final Filter GATE = new Filter()
	{
		@Override
		public void doFilter(HttpExchange x, Chain chain) throws IOException
		{
			if (OWNER.length < 2 || x.getLocalAddress().getPort() != Integer.parseInt(OWNER[0]))
			{
				chain.doFilter(x);
				return;
			}
			byte[] body = x.getRequestBody().readAllBytes();
			String text = new String(body, StandardCharsets.UTF_8), auth = String.valueOf(x.getRequestHeaders().getFirst("Authorization"));
			if ((CALL.matcher(text).find() || !LIST.matcher(text).find()) && !keyed(auth))
			{
				refuse(x, "port " + OWNER[0] + " answers only the desktop's own key: name yours as stack/desktop.py start printed it, <port>-<key>; one that was stopped is gone, whoever has its port now");
				return;
			}
			if (!CALL.matcher(text).find())
			{
				x.setStreams(new ByteArrayInputStream(body), null);
				chain.doFilter(x);
				return;
			}
			Matcher id = ID.matcher(text);
			long bound = WAIT + waits(text), end = System.nanoTime() + bound * 1_000_000;
			Buffered b = new Buffered(x, body);
			boolean held = false;
			try
			{
				held = ONE.tryLock(bound, TimeUnit.MILLISECONDS);
				if (held)
				{
					Thread w = new Thread(() ->
					{
						try
						{
							chain.doFilter(b);
						}
						catch (Throwable e)
						{
							b.fail = e;
						}
						finally
						{
							b.done.complete(null);
						}
					}, "devtools-call");
					w.setDaemon(true);
					w.start();
					b.done.get(Math.max(0, end - System.nanoTime()), TimeUnit.NANOSECONDS);
				}
			}
			catch (TimeoutException | InterruptedException | java.util.concurrent.ExecutionException e)
			{
				// answered below as no answer
			}
			finally
			{
				if (held)
				{
					ONE.unlock();
				}
			}
			synchronized (b)
			{
				b.closed = true;   // a late handler writes into a buffer no one reads
				if (b.done.isDone() && b.fail == null && b.code > 0)
				{
					b.responseHeaders.forEach((k, v) ->
					{
						if (!k.equalsIgnoreCase("Content-length") && !k.equalsIgnoreCase("Transfer-encoding"))
						{
							x.getResponseHeaders().put(k, v);
						}
					});
					byte[] r = b.out.toByteArray();
					x.sendResponseHeaders(b.code, r.length == 0 ? -1 : r.length);
					if (r.length > 0)
					{
						x.getResponseBody().write(r);
					}
					x.close();
					return;
				}
			}
			String why = b.fail != null ? "the desktop's devtools failed on the call: " + b.fail
				: (held ? "the desktop did not answer the call within " : "a call ahead held the desktop past ") + bound / 1000 + " s"
				+ " (its plugin hung: tools/track.sh restart <slug>, or down and up)";
			answer(x, 200, "application/json", ("{\"jsonrpc\":\"2.0\",\"id\":" + (id.find() ? id.group(1) : "null")
				+ ",\"error\":{\"code\":-32002,\"message\":\"" + why.replace("\\", "/").replace("\"", "'") + "\"}}").getBytes(StandardCharsets.UTF_8));
		}

		@Override
		public String description()
		{
			return "devtools owner";
		}
	};

	// the exchange a tools/call's handler answers into: the request as read, its response held until the filter sends it
	static final class Buffered extends HttpExchange
	{
		final HttpExchange x;
		final byte[] body;
		final Headers responseHeaders = new Headers();
		final CompletableFuture<Void> done = new CompletableFuture<>();
		final ByteArrayOutputStream out = new ByteArrayOutputStream()
		{
			@Override
			public synchronized void write(byte[] b, int off, int len)
			{
				if (!closed)
				{
					super.write(b, off, len);
				}
			}

			@Override
			public synchronized void write(int b)
			{
				if (!closed)
				{
					super.write(b);
				}
			}
		};
		InputStream in;
		volatile boolean closed;
		volatile int code;
		volatile Throwable fail;

		Buffered(HttpExchange x, byte[] body)
		{
			this.x = x;
			this.body = body;
			this.in = new ByteArrayInputStream(body);
		}

		@Override public Headers getRequestHeaders() { return x.getRequestHeaders(); }
		@Override public Headers getResponseHeaders() { return responseHeaders; }
		@Override public URI getRequestURI() { return x.getRequestURI(); }
		@Override public String getRequestMethod() { return x.getRequestMethod(); }
		@Override public HttpContext getHttpContext() { return x.getHttpContext(); }
		@Override public void close() { }
		@Override public InputStream getRequestBody() { return in; }
		@Override public OutputStream getResponseBody() { return out; }
		@Override public void sendResponseHeaders(int rCode, long len) { code = rCode; }
		@Override public InetSocketAddress getRemoteAddress() { return x.getRemoteAddress(); }
		@Override public int getResponseCode() { return code; }
		@Override public InetSocketAddress getLocalAddress() { return x.getLocalAddress(); }
		@Override public String getProtocol() { return x.getProtocol(); }
		@Override public Object getAttribute(String name) { return x.getAttribute(name); }
		@Override public void setAttribute(String name, Object value) { x.setAttribute(name, value); }
		@Override public void setStreams(InputStream i, OutputStream o) { if (i != null) in = i; }
		@Override public com.sun.net.httpserver.HttpPrincipal getPrincipal() { return x.getPrincipal(); }
	}

	static final class Owned extends HttpServer
	{
		final HttpServer s;

		Owned(HttpServer s)
		{
			this.s = s;
		}

		static HttpContext gated(HttpContext c)
		{
			c.getFilters().add(GATE);
			return c;
		}

		@Override public void bind(InetSocketAddress addr, int backlog) throws IOException { s.bind(addr, backlog); }
		@Override public void start() { s.start(); }
		@Override public void setExecutor(Executor e) { s.setExecutor(e); }
		@Override public Executor getExecutor() { return s.getExecutor(); }
		@Override public void stop(int delay) { s.stop(delay); }
		@Override public HttpContext createContext(String path, HttpHandler h) { return gated(s.createContext(path, h)); }
		@Override public HttpContext createContext(String path) { return gated(s.createContext(path)); }
		@Override public void removeContext(String path) { s.removeContext(path); }
		@Override public void removeContext(HttpContext c) { s.removeContext(c); }
		@Override public InetSocketAddress getAddress() { return s.getAddress(); }
	}
}
