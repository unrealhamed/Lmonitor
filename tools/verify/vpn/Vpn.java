package test.vpn;

import android.content.Intent;
import android.net.IpPrefix;
import android.net.VpnService;
import android.os.ParcelFileDescriptor;
import java.net.InetAddress;

/** For the tests only (android.py, "vpn"): a VPN that leads nowhere, set up like those people use: no app may go around it. lan=true: it leaves the home network alone. */
public class Vpn extends VpnService {
    private static ParcelFileDescriptor tun;

    @Override public int onStartCommand(Intent i, int flags, int id) {
        try {
            if (tun != null) { tun.close(); tun = null; }
            if (i.getBooleanExtra("off", false)) { stopSelf(); return START_NOT_STICKY; }
            Builder b = new Builder().setSession("Test").addAddress("10.77.0.2", 32).addRoute("0.0.0.0", 0);
            if (i.getBooleanExtra("lan", false)) b.excludeRoute(new IpPrefix(InetAddress.getByName("10.0.2.0"), 24));
            tun = b.establish();
        } catch (Exception e) { throw new RuntimeException(e); }
        return START_NOT_STICKY;
    }
}

