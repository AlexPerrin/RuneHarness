import java.lang.reflect.Method;
import java.lang.reflect.Modifier;

/**
 * Prints "iface impl implemented total" for each RuneLite API interface the plugin host backs.
 * A method counts as implemented when the host class (or a non-generated superclass) declares
 * it; methods that resolve to a generated *Stub/*Bag class throw or are inert, so they don't count.
 * Run by tools/progress.py with re/host/classes + the RuneLite jars + android.jar on the class path.
 */
public class ApiCoverage {
    public static void main(String[] args) throws Exception {
        boolean each = args.length > 0 && args[0].equals("--each");   // one line a method: "<iface>.<method>(<types>) done|missing"
        for (int i = each ? 1 : 0; i + 1 < args.length; i += 2) {
            // Load without initializing: host classes' static initializers may call into Native,
            // which has no library on the desktop JVM.
            ClassLoader cl = ApiCoverage.class.getClassLoader();
            Class<?> iface = Class.forName("net.runelite.api." + args[i], false, cl);
            Class<?> impl = Class.forName("net.runelite.host." + args[i + 1], false, cl);
            int total = 0, done = 0;
            StringBuilder missing = new StringBuilder();
            for (Method m : iface.getMethods()) {
                if (!Modifier.isAbstract(m.getModifiers())) continue;
                total++;
                String owner = impl.getMethod(m.getName(), m.getParameterTypes()).getDeclaringClass().getSimpleName();
                boolean stub = owner.endsWith("Stub") || owner.endsWith("Bag");
                if (stub) missing.append(' ').append(m.getName());
                else done++;
                if (each) {
                    StringBuilder types = new StringBuilder();
                    for (Class<?> t : m.getParameterTypes()) types.append(types.length() > 0 ? "," : "").append(t.getSimpleName());
                    System.out.println(args[i] + "." + m.getName() + "(" + types + ") " + (stub ? "missing" : "done"));
                }
            }
            if (!each) System.out.println(args[i] + " " + args[i + 1] + " " + done + " " + total + missing);
        }
    }
}
