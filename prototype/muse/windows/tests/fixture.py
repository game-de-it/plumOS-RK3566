"""Loopback only. Use the production handheld TLS endpoint and synthetic BLE packets."""
import asyncio
import os
import socket
import sys
import tempfile
from pathlib import Path
from onboarding import relay
from onboarding import Channel, Discovery, PORT

async def test():
    loop=asyncio.get_running_loop()
    with socket.socket() as server:
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server.bind(('127.0.0.1',PORT))
        server.setblocking(False)
        server.listen(1)
        udp,_=await loop.create_datagram_endpoint(Discovery,local_addr=('127.0.0.1',PORT))
        try:
            conn,_=await loop.sock_accept(server)
        finally:
            udp.close()
        with conn:
            channel=Channel(conn)
            code=await channel.connect()
            await channel.send(b'confirmed')
            assert await channel.read()==b'test-code '+code.encode()
            if "--sdk" in sys.argv:
                # Mock the device launcher and the internet check only. Feed actual
                # setup traffic to the same official SDK worker as a handheld.
                with tempfile.TemporaryDirectory() as d:
                    root=Path(d)
                    launcher=root/'bin'/'plumos-python'
                    launcher.parent.mkdir()
                    launcher.write_text("#!"+sys.executable+"\n"+"""
import sys,runpy
from musegadget import network
network.is_online=lambda:True
runpy.run_path(sys.argv[-1],run_name="__main__")
""")
                    launcher.chmod(0o700)
                    os.environ["PLUMOS_ROOT"]=d
                    try:
                        await relay(channel,root/'stage',root/'state',lambda *args: None)
                    except (ConnectionError,EOFError):
                        pass
                    assert not (root/'state').exists()
                    return
            assert await channel.read()==b'mgst_'+b'A'*43
            await channel.send(b'open MuseGadget123ABC')
            assert await channel.read()==b'ready'
            await channel.send(b'window')
            assert await channel.read()==b'mtu 247'
            assert await channel.read()==b'rx AQID'
            await channel.send(b'tx BAUG\ndrop')
            assert await channel.read()==b'lost'
            await channel.send(b'paired')

# Exercise discovery with an explicit FE preference, independent of the host.
with tempfile.TemporaryDirectory() as root:
    settings=Path(root)/'config/system/settings.json'
    settings.parent.mkdir(parents=True)
    settings.write_text('{"language":"fr.lang"}')
    os.environ["PLUMOS_ROOT"]=root
    asyncio.run(asyncio.wait_for(test(), 26))
