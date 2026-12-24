"use client";

import Link from "next/link";
import { useState } from "react";

import { CalendarIcon } from "../MeetingIcons";
import { MeetingControls } from "../MeetingControls";
import { HomeSidebar } from "./HomeSidebar";
import { MeetingsListPanel } from "./MeetingsListPanel";
import { RecordingsPanel } from "./RecordingsPanel";
import { MEETINGS_HOME_DATE_LABEL, MOCK_MEETING_LIST, MOCK_MEETING_RECORDINGS, meetingJoinPath } from "./homeMockData";
import type { MeetingListItem, MeetingRecordingItem, MeetingsHomeTab } from "./homeTypes";
import "../meetings.css";
import "./meetings-home.css";

type MeetingsHomeScreenProps = {
  tab?: MeetingsHomeTab;
};

/** Meetings list and Recordings home, matching Figma frames 945-4542 and 947-5422. */
export function MeetingsHomeScreen({ tab = "meetings" }: MeetingsHomeScreenProps) {
  const [selectedMeeting, setSelectedMeeting] = useState<MeetingListItem>(MOCK_MEETING_LIST[0]);
  const [selectedRecording, setSelectedRecording] = useState<MeetingRecordingItem>(
    MOCK_MEETING_RECORDINGS[0]
  );
  const [microphoneOn, setMicrophoneOn] = useState(true);
  const [cameraOn, setCameraOn] = useState(true);
  const isRecordings = tab === "recordings";

  return (
    <main className="fb-meeting fb-meeting--waiting fb-meeting--lobby fb-meeting--home">
      <div className="fb-meeting-lobby-shell">
        <header className="fb-meeting-home-header">
          <div className="fb-meeting-home-tabs" role="tablist" aria-label="Meetings sections">
            <Link
              href="/meetings"
              role="tab"
              aria-selected={!isRecordings}
              className={`fb-meeting-home-tab${!isRecordings ? " fb-meeting-home-tab--on" : ""}`}
            >
              Meetings
            </Link>
            <Link
              href="/meetings/recordings"
              role="tab"
              aria-selected={isRecordings}
              className={`fb-meeting-home-tab${isRecordings ? " fb-meeting-home-tab--on" : ""}`}
            >
              Recordings
            </Link>
          </div>
          <p className="fb-meeting-home-date">
            <CalendarIcon size={11} />
            {MEETINGS_HOME_DATE_LABEL}
          </p>
        </header>

        <div className="fb-meeting-lobby-body">
          <HomeSidebar />
          {isRecordings ? (
            <RecordingsPanel
              selectedId={selectedRecording.id}
              onSelect={setSelectedRecording}
            />
          ) : (
            <MeetingsListPanel selectedId={selectedMeeting.id} onSelect={setSelectedMeeting} />
          )}
        </div>

        <MeetingControls
          state="waiting"
          microphoneOn={microphoneOn}
          cameraOn={cameraOn}
          onToggleMicrophone={() => setMicrophoneOn((value) => !value)}
          onToggleCamera={() => setCameraOn((value) => !value)}
          actions={
            <div className="fb-meeting-lobby-actions">
              {isRecordings ? (
                <button type="button" className="fb-meeting-lobby-btn fb-meeting-lobby-btn--primary">
                  Watch recording
                </button>
              ) : (
                <Link
                  href={meetingJoinPath(selectedMeeting.id)}
                  className="fb-meeting-lobby-btn fb-meeting-lobby-btn--primary"
                >
                  Join
                </Link>
              )}
            </div>
          }
        />
      </div>
    </main>
  );
}
