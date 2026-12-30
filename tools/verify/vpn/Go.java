package test.vpn;

import android.app.Activity;
import android.content.Intent;
import android.os.Bundle;

/** adb may start this one; it hands the words on to the service. */
public class Go extends Activity {
    @Override protected void onCreate(Bundle s) { super.onCreate(s); android.net.VpnService.prepare(this); startService(new Intent(this, Vpn.class).putExtras(getIntent())); finish(); }
}
