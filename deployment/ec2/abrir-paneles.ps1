param(
    [string]$Servidor = 'ubuntu@54.152.170.23',
    [string]$IdentidadSSH = '3.90.201.229',
    [string]$Clave = 'C:\Users\rival\Downloads\toledo.pem'
)
# Keep this terminal open. Both forwards bind only to this computer's loopback.
# Preserve verification against the host key recorded before the lab changed IP.
ssh -N -i $Clave -o BatchMode=yes -o StrictHostKeyChecking=yes -o "HostKeyAlias=$IdentidadSSH" -o ExitOnForwardFailure=yes -o ServerAliveInterval=30 -o ServerAliveCountMax=3 -L 127.0.0.1:8055:127.0.0.1:8055 -L 127.0.0.1:5678:127.0.0.1:5678 $Servidor
