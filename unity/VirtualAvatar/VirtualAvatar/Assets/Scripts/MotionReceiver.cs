using System;
using System.Net;
using System.Net.Sockets;
using System.Threading;
using UnityEngine;

public sealed class MotionReceiver : MonoBehaviour
{
    [SerializeField] string host = "127.0.0.1";
    [SerializeField] int port = 9720;

    UdpClient udp;
    Thread receiveThread;
    volatile bool running;
    public readonly MotionReceiverCore core = new MotionReceiverCore();

    public MotionReceiverCounters Counters { get { return core.counters; } }

    void Start()
    {
        IPAddress address;
        if (!IPAddress.TryParse(host, out address)) address = Dns.GetHostAddresses(host)[0];
        udp = new UdpClient(address.AddressFamily);
        udp.Client.ReceiveBufferSize = 1 << 20;
        udp.Client.Bind(new IPEndPoint(address, port));
        running = true;
        receiveThread = new Thread(ReceiveLoop) { IsBackground = true, Name = "Motion UDP receiver" };
        receiveThread.Start();
    }

    void ReceiveLoop()
    {
        var remote = new IPEndPoint(IPAddress.Any, 0);
        while (running)
        {
            try
            {
                byte[] data = udp.Receive(ref remote);
                core.HandleDatagram(data, data.Length);
            }
            catch (ObjectDisposedException) { return; }
            catch (SocketException) { if (!running) return; }
        }
    }

    public MotionPacket TakeLatest() { return core.TakeLatest(); }

    void OnDestroy()
    {
        running = false;
        if (udp != null) udp.Close();
        if (receiveThread != null) receiveThread.Join(200);
    }
}
