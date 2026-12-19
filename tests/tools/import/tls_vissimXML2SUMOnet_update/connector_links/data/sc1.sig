<?xml version="1.0" encoding="UTF-8"?>
<sc id="1" name="Junc1">
    <signaldisplays>
        <display id="1" name="Red" state="RED"/>
        <display id="2" name="Green" state="GREEN"/>
        <display id="3" name="FlashGreen" state="FLASHING_GREEN"/>
        <display id="4" name="Amber" state="AMBER"/>
        <display id="5" name="Off" state="OFF"/>
    </signaldisplays>
    <signalsequences>
        <signalsequence id="1" name="Red-Green-FlashGreen-Amber">
            <state display="1"/>
            <state display="2"/>
            <state display="3"/>
            <state display="4"/>
        </signalsequence>
        <signalsequence id="2" name="Off-Green">
            <state display="5"/>
            <state display="2"/>
        </signalsequence>
    </signalsequences>
    <sgs>
        <sg id="1" defaultSignalSequence="1"/>
        <sg id="2" defaultSignalSequence="1"/>
        <sg id="3" defaultSignalSequence="2"/>
    </sgs>
    <progs>
        <prog id="1" cycletime="50000" name="main">
            <sgs>
                <sg sg_id="1" signal_sequence="1">
                    <fixedstates>
                        <fixedstate display="3" duration="2000"/>
                        <fixedstate display="4" duration="3000"/>
                    </fixedstates>
                    <cmds>
                        <cmd display="2" begin="5000"/>
                        <cmd display="1" begin="25000"/>
                    </cmds>
                </sg>
                <sg sg_id="2" signal_sequence="1">
                    <fixedstates>
                        <fixedstate display="3" duration="2000"/>
                        <fixedstate display="4" duration="3000"/>
                    </fixedstates>
                    <cmds>
                        <cmd display="2" begin="25000"/>
                        <cmd display="1" begin="40000"/>
                    </cmds>
                </sg>
                <sg sg_id="3" signal_sequence="2">
                    <fixedstates/>
                    <cmds>
                        <cmd display="5" begin="0"/>
                        <cmd display="2" begin="40000"/>
                    </cmds>
                </sg>
            </sgs>
        </prog>
    </progs>
</sc>
