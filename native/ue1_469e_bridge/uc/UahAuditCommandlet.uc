//=============================================================================
// UahAuditCommandlet: Headless UCC.exe package & map audit commandlet for UT99
// Requires OldUnreal 469+ or XC_Engine (`AllObjects` iterator in Commandlet).
// Place inside a UT99 script package `Classes/UahAuditCommandlet.uc` and run:
//   UCC.exe <PackageName>.UahAuditCommandlet <MapOrPackageName>
//=============================================================================
class UahAuditCommandlet extends Commandlet;

function int Main(string Parms)
{
    local string TargetName;
    local Object LoadedObj;
    local Actor A;
    local int StartCount, PathCount, LightCount, BrushCount;

    TargetName = Parms;
    while (Left(TargetName, 1) == " ")
        TargetName = Mid(TargetName, 1);
    if (Left(TargetName, 1) == "\"")
        TargetName = Mid(TargetName, 1);
    if (Right(TargetName, 1) == "\"")
        TargetName = Left(TargetName, Len(TargetName) - 1);

    Log("UAH_AUDIT_BEGIN " $ TargetName);
    if (TargetName == "")
    {
        Log("UAH_AUDIT_ERROR Missing target map or package argument.");
        return 1;
    }

    // Commandlets run with no level preloaded; load target map's MyLevel first.
    if (InStr(TargetName, ".") == -1)
        LoadedObj = DynamicLoadObject(TargetName $ ".MyLevel", class'Level', True);
    else
        LoadedObj = DynamicLoadObject(TargetName, class'Object', True);

    if (LoadedObj == None)
    {
        Log("UAH_AUDIT_ERROR Failed to load package/map: " $ TargetName);
        return 2;
    }

    // Iterate loaded actors (AllObjects supported on OldUnreal 469+ / XC_Engine)
    foreach AllObjects(class'Actor', A)
    {
        if (A.IsA('PlayerStart'))
            StartCount++;
        else if (A.IsA('PathNode'))
            PathCount++;
        else if (A.IsA('Light'))
            LightCount++;
        else if (A.IsA('Brush'))
            BrushCount++;
    }

    Log("UAH_AUDIT_SUMMARY PlayerStarts=" $ StartCount $
        " PathNodes=" $ PathCount $
        " Lights=" $ LightCount $
        " Brushes=" $ BrushCount);
    Log("UAH_AUDIT_END");
    return 0;
}

defaultproperties
{
    HelpCmd="UahAudit"
    HelpOneLiner="Audits UT99 map actor counts and reachability readiness headlessly"
    HelpUsage="UCC UahAudit <MapName>"
    HelpParm(0)="MapName"
    HelpDesc(0)="Target map or package to inspect"
    LogToStdout=True
    IsServer=False
    IsClient=False
    IsEditor=True
    LazyLoad=True
}
