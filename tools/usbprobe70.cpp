#include <stdio.h>
#include <string.h>
#include <unistd.h>
#include <sys/usbdi.h>
#include <sys/usbdci.h>

static void on_ins(usbd_connection *c, usbd_device_instance_t *i)
{
    (void)c;
    printf("INSERT path=%u devno=%u gen=%u v=%04x p=%04x\n",
           (unsigned)i->path, (unsigned)i->devno, (unsigned)i->generation,
           (unsigned)i->ident.vendor, (unsigned)i->ident.device);
    fflush(stdout);
}
static void on_rem(usbd_connection *c, usbd_device_instance_t *i)
{
    (void)c;
    printf("REMOVE path=%u devno=%u\n", (unsigned)i->path, (unsigned)i->devno);
    fflush(stdout);
}
int main(void)
{
    usbd_device_ident_t ident;
    usbd_funcs_t funcs;
    usbd_connect_parm_t cp;
    usbd_connection *conn = NULL;
    memset(&ident, 0xff, sizeof(ident));
    ident.vendor = 0x1bc0;
    ident.device = 0x0055;
    memset(&funcs, 0, sizeof(funcs));
    funcs.nentries = _USBDI_NFUNCS;
    funcs.insertion = on_ins;
    funcs.removal = on_rem;
    memset(&cp, 0, sizeof(cp));
    cp.vusb = 0x0110;
    cp.vusbd = 0x0101;
    cp.ident = &ident;
    cp.funcs = &funcs;
    cp.connect_wait = USBD_CONNECT_WAIT;
    cp.evtprio = 10;
    int r = usbd_connect(&cp, &conn);
    printf("usbd_connect r=%d conn=%p\n", r, (void *)conn);
    fflush(stdout);
    sleep(2);
    printf("done\n");
    fflush(stdout);
    return 0;
}
