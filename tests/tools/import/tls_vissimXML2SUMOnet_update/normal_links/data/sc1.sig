<?xml version="1.0" encoding="UTF-8"?>
<sc id="1" name="Junc1">
    <signaldisplays>
        <display id="1" name="Red" state="RED"/>
        <display id="2" name="RedAmber" state="REDAMBER"/>
        <display id="3" name="Green" state="GREEN"/>
        <display id="4" name="Amber" state="AMBER"/>
    </signaldisplays>
    <signalsequences>
        <signalsequence id="3" name="Red-RedAmber-Green-Amber">
            <state display="1"/>
            <state display="2"/>
            <state display="3"/>
            <state display="4"/>
        </signalsequence>
    </signalsequences>
    <sgs>
        <sg id="1" defaultSignalSequence="3"/>
        <sg id="2" defaultSignalSequence="3"/>
    </sgs>
    <progs>
        <prog id="1" cycletime="60000" name="day">
            <sgs>
                <sg sg_id="1" signal_sequence="3">
                    <fixedstates>
                        <fixedstate display="2" duration="3000"/>
                        <fixedstate display="4" duration="3000"/>
                    </fixedstates>
                    <cmds>
                        <cmd display="3" begin="2000"/>
                        <cmd display="1" begin="30000"/>
                    </cmds>
                </sg>
                <sg sg_id="2" signal_sequence="3">
                    <fixedstates>
                        <fixedstate display="2" duration="2000"/>
                        <fixedstate display="4" duration="3000"/>
                    </fixedstates>
                    <cmds>
                        <cmd display="1" begin="57000"/>
                        <cmd display="3" begin="33000"/>
                    </cmds>
                </sg>
            </sgs>
        </prog>
    </progs>
</sc>
